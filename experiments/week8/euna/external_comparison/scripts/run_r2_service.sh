#!/usr/bin/env bash

set -euo pipefail

BASE=experiments/week8/euna/external_comparison
OUT="$BASE/results/ros2_cli/R2"

export ROS_DOMAIN_ID=87
export ROS_LOCALHOST_ONLY=1

SERVER_PID=""
CLIENT_PID=""

cleanup() {
    for pid in "$CLIENT_PID" "$SERVER_PID"; do
        if [ -n "$pid" ]; then
            kill -TERM "$pid" 2>/dev/null || true
        fi
    done

    for pid in "$CLIENT_PID" "$SERVER_PID"; do
        if [ -n "$pid" ]; then
            wait "$pid" 2>/dev/null || true
        fi
    done
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

INITIAL=$(ros2 node list --no-daemon --spin-time 3)

if [ -n "$INITIAL" ]; then
    echo "Unexpected existing ROS nodes:"
    echo "$INITIAL"
    exit 1
fi

if [ -e "$OUT/runtime_graph.json" ]; then
    echo "Existing result found. Refusing overwrite."
    exit 1
fi

date -Iseconds > "$OUT/captured_at.txt"
git rev-parse HEAD > "$OUT/project_commit.txt"

printenv | grep -E \
  'ROS_DISTRO|ROS_DOMAIN_ID|ROS_LOCALHOST_ONLY' \
  > "$OUT/environment.txt"

SERVER=/opt/ros/humble/lib/demo_nodes_py/add_two_ints_server

test -x "$SERVER"

printf '%s\n' "$SERVER" > "$OUT/server_command.txt"

printf '%s\n' \
  "/usr/bin/python3 $BASE/scripts/r2_service_client.py" \
  > "$OUT/client_command.txt"

"$SERVER" > "$OUT/logs/server.log" 2>&1 &
SERVER_PID=$!

sleep 3

/usr/bin/python3 "$BASE/scripts/r2_service_client.py" \
  > "$OUT/logs/client.log" 2>&1 &

CLIENT_PID=$!

for i in $(seq 1 20); do
    if grep -q 'SERVICE_RESULT=5' "$OUT/logs/client.log"; then
        break
    fi
    sleep 1
done

grep 'SERVICE_RESULT=5' "$OUT/logs/client.log"

kill -0 "$SERVER_PID"
kill -0 "$CLIENT_PID"

ros2 node list | tee "$OUT/raw/node_list.txt"

ros2 node info /add_two_ints_server \
  | tee "$OUT/raw/add_two_ints_server.txt"

ros2 node info /external_service_client \
  | tee "$OUT/raw/external_service_client.txt"

ros2 service list -t \
  | tee "$OUT/raw/service_list.txt"

ros2 service type /add_two_ints \
  | tee "$OUT/raw/service_type.txt"

ros2 topic list -t > "$OUT/raw/topic_list.txt"
ros2 action list -t > "$OUT/raw/action_list.txt"

cat > "$OUT/node_package_map.json" <<'JSON'
{
  "/add_two_ints_server": "demo_nodes_py",
  "/external_service_client": "external_experiment"
}
JSON

python scripts/collect_runtime_graph.py \
  --package-map "$OUT/node_package_map.json" \
  --coverage partial \
  --launch-profile external_cli_R2 \
  --output "$OUT/runtime_graph.json"

cat "$OUT/runtime_graph.json"

cleanup

SERVER_PID=""
CLIENT_PID=""

sleep 3

ros2 node list --no-daemon --spin-time 3 \
  | tee "$OUT/shutdown_nodes.txt"

date -Iseconds > "$OUT/shutdown_at.txt"

if [ -s "$OUT/shutdown_nodes.txt" ]; then
    echo "Unexpected nodes remain"
    exit 1
fi

echo "R2 CAPTURE COMPLETE"
