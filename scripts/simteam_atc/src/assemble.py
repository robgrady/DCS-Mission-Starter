"""Build the Nellis example single DO SCRIPT FILE action using only the Python standard library."""
from pathlib import Path
import argparse
def assemble(output, modules):
    parts = ["-- SimTeam ATC 1.5.0 / generated file / load once at mission start"]
    for path in modules:
        parts.append('-- '+path.name+'\ndo\n'+path.read_text(encoding='utf-8').rstrip()+'\nend')
    output.write_text('\n\n'.join(parts)+'\n',encoding='utf-8')
if __name__ == '__main__':
    root = Path(__file__).resolve().parent
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=root/'LancerGround.lua')
    parser.add_argument('--profile',type=Path,default=root/'Nellis.lua')
    parser.add_argument('--scene',type=Path,default=root/'NellisRamp.lua')
    parser.add_argument('--no-scene',action='store_true')
    parser.add_argument('--recovery-profile',type=Path,help='Add the arrival engine, calls and supplied profile')
    parser.add_argument('--recovery-calls',type=Path,default=root/'RecoveryCalls.lua')
    parser.add_argument('--ford-profile',type=Path,help='Add Ford departure and recovery with shared field coordination')
    parser.add_argument('--ford-calls',type=Path,default=root/'FordCalls.lua')
    parser.add_argument('--air-exercise',type=Path,help='Append a mission-specific air exercise after the controllers')
    args=parser.parse_args()
    inputs=[root/'SimTeamATC.lua']+([] if args.no_scene else [args.scene])
    if args.ford_profile or args.recovery_profile:
        inputs.append(root/'SimTeamRecovery.lua')
    if args.ford_profile:
        inputs.extend([root/'SimTeamField.lua',args.ford_calls,args.ford_profile])
    inputs.append(args.profile)
    if args.recovery_profile:
        inputs.extend([args.recovery_calls,args.recovery_profile])
    if args.air_exercise:
        inputs.append(args.air_exercise)
    if any(f.resolve()==args.out.resolve() for f in inputs):
        parser.error('Output must be distinct from source files')
    assemble(args.out,inputs)
