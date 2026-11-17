#!/bin/sh
set -eu
# Free Render services have no pre-deploy hook. One instance runs these
# idempotent forward migrations before opening the HTTP listener.
flask --app clubhub db upgrade
flask --app clubhub bootstrap-demo
exec gunicorn --config gunicorn.conf.py 'clubhub:create_app()'
