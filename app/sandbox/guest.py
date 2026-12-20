import json
import sys
from importlib import import_module
from types import ModuleType

from wit_world import exports


# The component bundles these animation libraries when it is built.
for library in ("collections", "colorsys", "functools", "itertools", "math", "random", "time"):
    import_module(library)


class Run(exports.Run):
    def run(self) -> None:
        output = sys.stdout
        sys.stdout = sys.stderr

        def emit(record):
            print(json.dumps(record, separators=(",", ":")), file=output, flush=True)

        def send_frame(frame):
            emit({"frame": frame})

        sdk = ModuleType("stripserver_plugin")
        sdk.PIXEL_COUNT = int(sys.argv[1])
        sdk.send_frame = send_frame
        sys.modules[sdk.__name__] = sdk

        try:
            source = sys.stdin.buffer.read()
            exec(compile(source, "<plugin>", "exec"), {"__name__": "__main__"})
        except Exception as error:
            emit({"error": f"{type(error).__name__}: {error}"[:300]})
