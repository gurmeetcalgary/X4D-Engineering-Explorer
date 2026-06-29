from core.client_store import *

# Backwards-compatible wrappers using Default Client when old code imports project_store.
def projects_root():
    return clients_root()

def project_folder(project_name):
    return project_folder(DEFAULT_CLIENT_NAME, project_name)

def project_file(project_name):
    return project_file(DEFAULT_CLIENT_NAME, project_name)
