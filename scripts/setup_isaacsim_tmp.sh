#!/usr/bin/env bash
# Keep the local reverse SOCKS tunnel running: ssh -N -R 127.0.0.1:17890 nr12
# Run from the repository root: bash scripts/setup_isaacsim_tmp.sh
set -e

SCRIPT_DIR=$( cd -- "$( dirname -- "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )
source "$HOME/anaconda3/etc/profile.d/conda.sh"
CONDA_ROOT=$(conda info --base)
upstream_proxy=${ISAACSIM_PROXY_URL:-socks5h://127.0.0.1:17890}
proxy_tmp=$(mktemp -d)
proxy_pid=
cleanup() {
  if [[ -n $proxy_pid ]] && kill -0 "$proxy_pid" 2>/dev/null; then
    kill "$proxy_pid"
    wait "$proxy_pid" || [[ $? -eq 143 ]]
  fi
  rm -rf "$proxy_tmp"
}
trap cleanup EXIT

# Run the HTTP-to-SOCKS bridge from a temporary wheel, outside the training environment.
"$CONDA_ROOT/bin/python" -I -m pip download --no-deps --dest "$proxy_tmp" \
  --proxy "$upstream_proxy" 'pproxy==2.7.9'
http_proxy=http://127.0.0.1:${ISAACSIM_HTTP_PROXY_PORT:-17891}
PYTHONPATH="$proxy_tmp/pproxy-2.7.9-py3-none-any.whl" \
  /usr/bin/python3 -m pproxy -l "$http_proxy" -r "${upstream_proxy/socks5h:/socks5:}" &
proxy_pid=$!
if ! curl --fail --silent --show-error --head --retry 5 --retry-connrefused \
  --retry-delay 1 --max-time 20 --proxy "$http_proxy" https://pypi.org/simple/pip/ \
  > /dev/null 2> "$proxy_tmp/check.log"; then
  cat "$proxy_tmp/check.log" >&2
  exit 1
fi
kill -0 "$proxy_pid"

export http_proxy
export https_proxy=$http_proxy all_proxy=$http_proxy
export HTTP_PROXY=$http_proxy HTTPS_PROXY=$http_proxy ALL_PROXY=$http_proxy
export no_proxy=localhost,127.0.0.1,::1
export NO_PROXY=$no_proxy

# Keep all package sources, versions and installation steps in the original script.
bash "$SCRIPT_DIR/setup_isaacsim.sh" "$@"
