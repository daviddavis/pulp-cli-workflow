#!/bin/sh

# Callback services can only be added by an administrator with a management command, so
# register one for the CLI tests to attach to workflows.

set -eu

if "${CONTAINER_RUNTIME}" exec "pulp-ephemeral" id pulp
then
  PULP_USER="pulp"
else
  PULP_USER="root"
fi

echo "Setup the test callback service"
"${CONTAINER_RUNTIME}" exec "pulp-ephemeral" su "${PULP_USER}" -c "pulpcore-manager add-callback-service cli_test_callback /bin/echo"
