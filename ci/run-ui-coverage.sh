#!/usr/bin/env bash
set -euo pipefail
work="$(mktemp -d "$RUNNER_TEMP/socks-ui.XXXXXX")"
wrapper=""
server_pid=""
cleanup() {
  if [[ -n "$server_pid" ]]; then kill -TERM "$server_pid" 2>/dev/null || true; fi
  if [[ -n "$wrapper" ]]; then kill -TERM "$wrapper" 2>/dev/null || true; fi
  rm -rf "$work"
}
trap cleanup EXIT
mkdir -p coverage-ui
app="$GITHUB_WORKSPACE/SocksShoppingStore/bin/Release/net8.0/SocksShoppingStore.dll"
test -f "$app"
cat > "$work/server.sh" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
printf '%s\n' "$$" > "$SOCKS_SERVER_PID_FILE"
exec dotnet "$SOCKS_APP_DLL" --urls http://127.0.0.1:5123
EOF
chmod 700 "$work/server.sh"
export SOCKS_SERVER_PID_FILE="$work/server.pid" SOCKS_APP_DLL="$app"
if curl -fsS --max-time 2 http://127.0.0.1:5123/healthz >/dev/null 2>&1; then
  echo "Unexpected existing UI server." >&2; exit 1
fi
"$HOME/.dotnet/tools/coverlet" "$app" \
  --target "$work/server.sh" \
  --format cobertura \
  --output "$GITHUB_WORKSPACE/coverage-ui/coverage.cobertura.xml" \
  --include "[SocksShoppingStore]SocksShoppingStore.Controllers.*;[SocksShoppingStore]SocksShoppingStore.Services.*;[SocksShoppingStore]SocksShoppingStore.Data.*;[SocksShoppingStore]SocksShoppingStore.Middleware.*;[SocksShoppingStore]SocksShoppingStore.RequestMetrics*" \
  --exclude "[SocksShoppingStore]AspNetCoreGeneratedDocument.*" \
  --exclude-by-file "**/*.cshtml;**/Views/*" > "$work/server.log" 2>&1 &
wrapper=$!
ready=false
for attempt in {1..60}; do
  kill -0 "$wrapper" 2>/dev/null || break
  if [[ -s "$work/server.pid" ]]; then
    read -r server_pid < "$work/server.pid"
    [[ "$server_pid" =~ ^[0-9]+$ ]]
    if kill -0 "$server_pid" 2>/dev/null && curl -fsS --max-time 2 http://127.0.0.1:5123/healthz >/dev/null; then
      ready=true; break
    fi
  fi
  sleep 1
done
if [[ "$ready" != true ]]; then echo "Instrumented UI server did not become ready." >&2; exit 1; fi
status=0
BASE_URL=http://127.0.0.1:5123 RUN_UI_TESTS=1 IGNORE_CERT_ERRORS=0 USE_TEST_FACTORY=0 \
  dotnet test SocksShoppingStore.Tests/SocksShoppingStore.Tests.csproj -c Release --no-build --no-restore \
    --filter "TestCategory=UI-Smoke" --logger "trx;LogFileName=ui.trx" \
    --results-directory SocksShoppingStore.Tests/TestResults/UI || status=$?
kill -TERM "$server_pid"
server_pid=""
for attempt in {1..45}; do
  if ! kill -0 "$wrapper" 2>/dev/null; then break; fi
  sleep 1
done
if kill -0 "$wrapper" 2>/dev/null; then echo "Coverage finalization timed out." >&2; exit 1; fi
wait "$wrapper"
wrapper=""
test -s coverage-ui/coverage.cobertura.xml
exit "$status"
