"""py2app entry point. Keep this thin -- the real code lives in misespet/."""

from misespet.app import main

if __name__ == "__main__":
    raise SystemExit(main())
