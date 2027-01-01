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
            return archive_workspace(out.read_bytes(), result.get("warnings", ()), recipe.era)
    except USER_ERRORS as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except InvalidMission as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
