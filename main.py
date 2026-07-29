"""py2app entry point. Keep this thin -- the real code lives in salahpet/."""

from salahpet.app import main

if __name__ == "__main__":
    raise SystemExit(main())
