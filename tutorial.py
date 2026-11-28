"""Launch the basic test map directly (historical command)."""
from levels.sandbox import SandboxLevel
from main import cli


if __name__ == '__main__':
    cli(SandboxLevel)
