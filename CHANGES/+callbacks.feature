Added callback support: `pulp workflow create --callback <service>:<type>` attaches callbacks when
creating a workflow, `pulp workflow callback add` and `remove` attach and detach callbacks on an
existing workflow (requires pulp-workflow>=0.5.0), and a new `pulp workflow callback-service` command
group (`list`, `show`) browses the callback services an administrator has registered.
