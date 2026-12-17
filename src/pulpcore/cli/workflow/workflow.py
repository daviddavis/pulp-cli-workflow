import json
import typing as t
from datetime import datetime

import click
from pulp_cli.generic import (
    PulpCLIContext,
    href_option,
    name_option,
    pass_entity_context,
    pass_pulp_context,
    pulp_command,
)

from pulp_glue.common.context import DATETIME_FORMATS, PulpEntityContext
from pulp_glue.common.i18n import get_translation
from pulp_glue.workflow.context import (
    PulpCallbackServiceContext,
    PulpWorkflowContext,
    PulpWorkflowRunContext,
)

translation = get_translation(__name__)
_ = translation.gettext

CALLBACK_TYPES = ["running", "completed", "failed", "finished"]

callback_type_option = click.option(
    "--type",
    "callback_type",
    required=True,
    type=click.Choice(CALLBACK_TYPES, case_sensitive=False),
    help=_(
        "The workflow lifecycle event that triggers the callback. 'finished' fires on any "
        "non-canceled terminal state (completed or failed)."
    ),
)

callback_service_option = click.option(
    "--callback-service",
    "callback_service",
    required=True,
    help=_("Callback service to attach or detach, by name, href or PRN."),
)


def _callback_service_href(pulp_ctx: PulpCLIContext, value: str) -> str:
    """Resolve a callback service given by name, href or PRN to its href."""
    service_ctx = PulpCallbackServiceContext(pulp_ctx)
    if value.startswith("/"):
        service_ctx.pulp_href = value
        # Fetch it so a nonexistent href fails here with a clear message.
        service_ctx.entity
    elif value.startswith("prn:"):
        service_ctx.entity = {"prn__in": [value]}
    else:
        service_ctx.entity = {"name": value}
    return service_ctx.pulp_href


def _parse_callback(pulp_ctx: PulpCLIContext, value: str) -> dict[str, str]:
    """Parse a '<callback-service>:<type>' value into a workflow callback entry."""
    service, sep, callback_type = value.rpartition(":")
    callback_type = callback_type.lower()
    if not sep or not service or callback_type not in CALLBACK_TYPES:
        raise click.ClickException(
            _(
                "--callback must be in the form <callback-service>:<type> where type is one of "
                "{types}, got: {value}"
            ).format(types=", ".join(CALLBACK_TYPES), value=value)
        )
    return {
        "callback_service": _callback_service_href(pulp_ctx, service),
        "callback_type": callback_type,
    }


@pulp_command()
@click.option("--name", required=True)
@click.option(
    "--start-time",
    "start_time",
    default=None,
    type=click.DateTime(formats=DATETIME_FORMATS),
    help=_("ISO 8601 datetime for when the workflow should first run. Defaults to now."),
)
@click.option(
    "--dispatch-interval",
    "dispatch_interval",
    default=None,
    type=click.STRING,
    help=_(
        "If set, the interval on which the workflow re-runs, creating a new run each time "
        "(e.g. '1 00:00:00' for daily or '01:00:00' for hourly). If omitted, the workflow "
        "runs exactly once at start-time."
    ),
)
@click.option(
    "--task",
    "tasks",
    multiple=True,
    type=click.STRING,
    help=_(
        "JSON object describing a workflow task. Can be specified multiple times. "
        "Each object should have 'task_name' and optionally 'task_args', 'task_kwargs', "
        "and 'reserved_resources'. Each entry of 'task_args' is an object with either a literal "
        "'value' or, in any task but the first, a 'content_type' ('app_label.model') naming a "
        "resource created by the previous task. Each entry of 'task_kwargs' is the same plus a "
        "'kwarg_key'. For example: "
        '\'{"task_name": "...", "task_args": [{"value": 1}], '
        '"task_kwargs": [{"kwarg_key": "name", "value": "foo"}]}\''
    ),
)
@click.option(
    "--callback",
    "callbacks",
    multiple=True,
    type=click.STRING,
    help=_(
        "Callback to attach, in the form <callback-service>:<type>, where the callback service "
        "is given by name, href or PRN and type is one of running, completed, failed or "
        "finished. Can be specified multiple times."
    ),
)
@click.option(
    "--label",
    "pulp_labels",
    multiple=True,
    type=click.STRING,
    help=_("Label in the form key=value. Can be specified multiple times."),
)
@pass_entity_context
@pass_pulp_context
def create(
    pulp_ctx: PulpCLIContext,
    entity_ctx: PulpEntityContext,
    /,
    name: str,
    start_time: datetime | None,
    dispatch_interval: str | None,
    tasks: tuple[str, ...],
    callbacks: tuple[str, ...],
    pulp_labels: tuple[str, ...],
) -> None:
    """Create a workflow."""
    assert isinstance(entity_ctx, PulpWorkflowContext)

    body: dict[str, t.Any] = {"name": name}

    if start_time is not None:
        body["start_time"] = start_time

    if dispatch_interval is not None:
        body["dispatch_interval"] = dispatch_interval

    if tasks:
        parsed_tasks = []
        for task_json in tasks:
            try:
                parsed_tasks.append(json.loads(task_json))
            except json.JSONDecodeError as e:
                raise click.ClickException(_("Invalid JSON for --task: {err}").format(err=str(e)))
        body["tasks"] = parsed_tasks

    if callbacks:
        body["callbacks"] = [_parse_callback(pulp_ctx, value) for value in callbacks]

    if pulp_labels:
        labels: dict[str, str] = {}
        for label in pulp_labels:
            if "=" not in label:
                raise click.ClickException(
                    _("Label must be in the form key=value, got: {label}").format(label=label)
                )
            key, value = label.split("=", 1)
            labels[key] = value
        body["pulp_labels"] = labels

    result = entity_ctx.create(body=body)
    pulp_ctx.output_result(result)


@pulp_command()
@name_option
@href_option
@pass_entity_context
@pass_pulp_context
def cancel(
    pulp_ctx: PulpCLIContext,
    entity_ctx: PulpEntityContext,
    /,
) -> None:
    """Stop a workflow.

    Removes the workflow's schedule so no further runs are created and cancels any of its
    runs that are still in progress. This is idempotent.
    """
    assert isinstance(entity_ctx, PulpWorkflowContext)

    result = entity_ctx.cancel()
    pulp_ctx.output_result(result)


@pulp_command(name="cancel")
@href_option
@pass_entity_context
@pass_pulp_context
def run_cancel(
    pulp_ctx: PulpCLIContext,
    entity_ctx: PulpEntityContext,
    /,
) -> None:
    """Cancel a waiting or running workflow run."""
    assert isinstance(entity_ctx, PulpWorkflowRunContext)

    entity = entity_ctx.entity
    if entity["state"] not in ("waiting", "running"):
        raise click.ClickException(
            _("Workflow run '{href}' is in state '{state}' and cannot be canceled.").format(
                href=entity["pulp_href"], state=entity["state"]
            )
        )
    result = entity_ctx.cancel()
    pulp_ctx.output_result(result)


@pulp_command(name="add")
@name_option
@href_option
@callback_service_option
@callback_type_option
@pass_entity_context
@pass_pulp_context
def callback_add(
    pulp_ctx: PulpCLIContext,
    entity_ctx: PulpEntityContext,
    /,
    callback_service: str,
    callback_type: str,
) -> None:
    """Attach a callback service to an existing workflow.

    The change applies to runs that reach the lifecycle event afterwards.
    """
    assert isinstance(entity_ctx, PulpWorkflowContext)

    entity_ctx.add_callback(_callback_service_href(pulp_ctx, callback_service), callback_type)


@pulp_command(name="remove")
@name_option
@href_option
@callback_service_option
@callback_type_option
@pass_entity_context
@pass_pulp_context
def callback_remove(
    pulp_ctx: PulpCLIContext,
    entity_ctx: PulpEntityContext,
    /,
    callback_service: str,
    callback_type: str,
) -> None:
    """Detach a callback service from an existing workflow.

    Callbacks already dispatched for the workflow finish first, and past runs keep their callback
    history.
    """
    assert isinstance(entity_ctx, PulpWorkflowContext)

    entity_ctx.remove_callback(_callback_service_href(pulp_ctx, callback_service), callback_type)
