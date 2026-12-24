from typing import Annotated

from fastapi import Depends, Request

from app.actions.registry import ActionRegistry


def _registry(request: Request) -> ActionRegistry:
    registry: ActionRegistry = request.app.state.actions
    return registry


RegistryDep = Annotated[ActionRegistry, Depends(_registry)]
