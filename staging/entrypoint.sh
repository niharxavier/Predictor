#!/bin/sh
set -eu
umask 077
python - <<'PY'
import json, os, pathlib
config = json.loads(pathlib.Path("/app/ov.conf").read_text())
config["server"]["root_api_key"] = os.environ["OPENVIKING_ROOT_API_KEY"]
config["embedding"]["dense"]["api_key"] = os.environ["OPENAI_API_KEY"]
config["vlm"]["api_key"] = os.environ["ANTHROPIC_API_KEY"]
pathlib.Path("/tmp/stage.json").write_text(json.dumps(config))
PY
export OPENVIKING_CONFIG_FILE=/tmp/stage.json
exec openviking-server
