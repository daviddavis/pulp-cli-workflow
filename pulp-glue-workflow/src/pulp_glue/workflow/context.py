import typing as t

from pulp_glue.common.context import (
    EntityDefinition,
    PluginRequirement,
    PulpEntityContext,
)
from pulp_glue.common.i18n import get_translation

translation = get_translation(__package__)
_ = translation.gettext


class PulpWorkflowContext(PulpEntityContext):
    ENTITY = _("workflow")
    ENTITIES = _("workflows")
    HREF = "workflow_workflow_href"
    HREF_PATTERN = r"workflow/workflows/[^/]+/"
    ID_PREFIX = "workflow_workflows"
    NEEDS_PLUGINS = [PluginRequirement("workflow")]
    NULLABLES: t.ClassVar[set[str]] = set()

    CANCEL_ID = "workflows_cancel"

    def cancel(self) -> t.Any:
        return self.call(
            "cancel",
            parameters={self.HREF: self.pulp_href},
            body={"state": "canceled"},
        )

    def add_callback(self, callback_service_href: str, callback_type: str) -> t.Any:
        """Attach a callback service to this workflow for a lifecycle event (runs as a task)."""
        self.pulp_ctx.needs_plugin(
            PluginRequirement(
                "workflow",
                specifier=">=0.5.0.dev",
                feature=_("attaching callbacks to existing workflows"),
            )
        )
        return self.call(
            "add_callback",
            parameters={self.HREF: self.pulp_href},
            body={"callback_service": callback_service_href, "callback_type": callback_type},
        )

    def remove_callback(self, callback_service_href: str, callback_type: str) -> t.Any:
        """Detach a callback service from this workflow (runs as a task)."""
        self.pulp_ctx.needs_plugin(
            PluginRequirement(
                "workflow",
                specifier=">=0.5.0.dev",
                feature=_("detaching callbacks from existing workflows"),
            )
        )
        return self.call(
            "remove_callback",
            parameters={self.HREF: self.pulp_href},
            body={"callback_service": callback_service_href, "callback_type": callback_type},
        )

    def preprocess_entity(self, body: EntityDefinition, partial: bool = False) -> EntityDefinition:
        body = super().preprocess_entity(body, partial=partial)
        return body


class PulpCallbackServiceContext(PulpEntityContext):
    """Read-only access to callback services.

    Callback services run executables on the worker host, so they can only be added and removed
    by an administrator with the ``add-callback-service`` and ``remove-callback-service``
    management commands. The API (and therefore this context) exposes them read-only.
    """

    ENTITY = _("callback service")
    ENTITIES = _("callback services")
    HREF = "workflow_callback_service_href"
    HREF_PATTERN = r"workflow/callback-services/[^/]+/"
    ID_PREFIX = "workflow_callback_services"
    NEEDS_PLUGINS = [PluginRequirement("workflow")]
    NULLABLES: t.ClassVar[set[str]] = set()


class PulpWorkflowRunContext(PulpEntityContext):
    ENTITY = _("workflow run")
    ENTITIES = _("workflow runs")
    # Runs are canonically served from the nested route
    # (/workflow/workflows/<workflow_pk>/runs/<pk>/), which is what a run's pulp_href points to
    # and where retrieve/cancel live. ID_PREFIX and HREF therefore follow the nested viewset.
    HREF = "workflow_workflows_workflow_run_href"
    HREF_PATTERN = r"workflow/workflows/[^/]+/runs/[^/]+/"
    ID_PREFIX = "workflow_workflows_runs"
    # Listing uses the flat, list-only collection (/workflow/workflow-runs/) so runs can be
    # scoped across workflows via the `workflow` query filter rather than a path parameter.
    LIST_ID = "workflow_workflow_runs_list"
    NEEDS_PLUGINS = [PluginRequirement("workflow")]
    NULLABLES: t.ClassVar[set[str]] = set()

    CANCEL_ID = "workflow_runs_cancel"

    def cancel(self) -> t.Any:
        return self.call(
            "cancel",
            parameters={self.HREF: self.pulp_href},
            body={"state": "canceled"},
        )
