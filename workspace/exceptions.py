"""
Custom exceptions used by the Workspace subsystem.
"""


class WorkspaceError(Exception):
    """Base exception for all workspace-related errors."""


class WorkspaceAlreadyExistsError(WorkspaceError):
    """Raised when attempting to create an existing workspace."""


class WorkspaceNotFoundError(WorkspaceError):
    """Raised when a workspace cannot be found."""


class InvalidWorkspaceError(WorkspaceError):
    """Raised when the workspace structure is invalid."""


class ConfigurationError(WorkspaceError):
    """Raised when configuration is invalid or corrupted."""


class ProjectInitializationError(WorkspaceError):
    """Raised when project initialization fails."""


class RegistryError(WorkspaceError):
    """Raised when the workspace registry encounters an error."""