"""Preview the same archive the Builder would download, without recording a download."""
import tempfile
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from missiongen import Recipe
from missiongen.miz_edit import InvalidMission
from missiongen.workspace import archive_workspace

from .artifact_service import USER_ERRORS, generate

router = APIRouter()


class WorkspaceRequest(BaseModel):
    recipe: dict


@router.post("/api/workspace-preview")
def workspace_preview(request: WorkspaceRequest):
    try:
        recipe = Recipe.from_dict(request.recipe)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "workspace.miz"
            result = generate(recipe, str(out))
            workspace = archive_workspace(out.read_bytes(), result.get("warnings", ()), recipe.era)
            if recipe.squadron:
                workspace["squadron"] = result["stats"]["squadron"]
            return workspace
    except USER_ERRORS as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except InvalidMission as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


class SquadronCatalogRequest(WorkspaceRequest):
    aircraft: str | None = None
    field: str | None = None


@router.post("/api/squadron-catalog")
def squadron_catalog(request: SquadronCatalogRequest):
    """Resolve friendly bases using the same date, side and map as the exported mission."""
    from missiongen.builder import StarterBuilder, prepare_world, aircraft_in_era
    from missiongen.squadron import lead_call, support_catalog, liveries, callsign, aircraft_type
    from missiongen.squadron_flights import available_stands
    from missiongen.squadron import parking_hint, select_home
    from missiongen.recipe import RecipeError
    from missiongen.visual_airfields import flight_chart
    from .catalog_routes import flyable_aircraft
    from .generation import capacity
    try:
        with capacity.slot():
            r = Recipe.from_dict({**request.recipe, 'squadron': None, 'start_parking': None})
            builder = StarterBuilder(r)
            ctx = prepare_world(builder)
            home = ctx.home if r.home_airbase else select_home(r, ctx.own_fields)
            if request.aircraft:
                unit = aircraft_type(request.aircraft)
                field = next((a for a in ctx.own_fields if a.name == request.field), None)
                if request.field in (None, 'home'):
                    field = home
                if field is None and request.field != 'CARRIER':
                    raise RecipeError('Select a friendly airfield on this map.')
                stands = available_stands(field, unit, r) if field else []
                return dict(**flight_chart(r.map, field, stands, unit), home=home.name,
                            lead_callsign=lead_call(r, ctx.own_country.use_western_callsigns),
                            hint=parking_hint(ctx.own_fields, field, unit, 1, r) if field and not stands else None,
                            liveries=liveries(r, request.aircraft))
            aircraft = [dict(key=a['key'], label=a['id']) for a in flyable_aircraft()
                        if not a.get('upcoming') and aircraft_in_era(a['key'], builder.eras[r.era])]
            hint = None
            if not ctx.carrier_home and r.start in ('cold', 'warm'):
                unit = aircraft_type(r.aircraft)
                if len(available_stands(home, unit, r)) < r.slots:
                    hint = (f'Lead parking at {home.name} cannot fit this flight. Change the lead in Builder. '
                            + parking_hint(ctx.own_fields, home, unit, r.slots, r))
            return dict(parking_hint=hint, airfields=[dict(id=a.id, name=a.name) for a in ctx.own_fields],
                        home=home.name, aircraft=aircraft, support=support_catalog(r),
                        callsigns=callsign.pool(), lead_callsign=lead_call(r, ctx.own_country.use_western_callsigns))
    except USER_ERRORS as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
