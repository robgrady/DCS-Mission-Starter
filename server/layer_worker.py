"""One bounded process per upload. Receive bytes on stdin, return one report and optional ZIP."""
import json
import sys


def main():
    if sys.platform.startswith("linux"):
        import resource
        cap = 240 * 1024 ** 2
        resource.setrlimit(resource.RLIMIT_DATA, (cap, cap))
        resource.setrlimit(resource.RLIMIT_CPU, (18, 20))
    from missiongen.miz_edit import InvalidMission
    try:
        # Only the server can select this branch. Layer options remain data.
        if sys.argv[2:] in (['dks'], ['dks-pages']):
            from .dks_review import review
            original = sys.stdin.buffer.read(int(sys.argv[1]))
            returned = sys.stdin.buffer.read() or None
            if sys.argv[2] == 'dks-pages':
                info, payload = review(original, returned, pages_only=True)
            else:
                info, payload = review(original, returned), b''
        else:
            from missiongen.mission_layers import process
            info, payload = process(sys.stdin.buffer.read(), json.loads(sys.argv[1]))
    except InvalidMission as exc:
        info, payload = {'error': str(exc)}, b''
    except Exception:
        info, payload = {'error': 'Cannot read this mission. Choose a native .miz saved in the DCS Mission Editor.'}, b''
    sys.stdout.buffer.write(json.dumps(info).encode() + b'\n')
    sys.stdout.buffer.write(payload)


if __name__ == '__main__':
    main()
