import csv
import os
import sys

# OPENMETADATA
from metadata.ingestion.ometa.ometa_api import OpenMetadata
from metadata.generated.schema.entity.services.connections.metadata.openMetadataConnection import (
    OpenMetadataConnection,
    AuthProvider,
)

from metadata.generated.schema.entity.services.databaseService import DatabaseService
from metadata.generated.schema.entity.data.database import Database
from metadata.generated.schema.entity.data.databaseSchema import DatabaseSchema
from metadata.generated.schema.type import basic

from metadata.generated.schema.type.entityReference import EntityReference

from metadata.generated.schema.security.client.openMetadataJWTClientConfig import (
    OpenMetadataJWTClientConfig,
)

from metadata.generated.schema.entity.data.table import Table

from metadata.ingestion.ometa.mixins.patch_mixin_utils import (
    PatchOperation,
)

# Server configuration
server_config = OpenMetadataConnection(
    hostPort="http://localhost:8585/api",
    authProvider=AuthProvider.openmetadata,
    securityConfig=OpenMetadataJWTClientConfig(
        jwtToken="XXXXXXXXXXXXXXXXXXXXXX",
    ),
)

metadata = OpenMetadata(server_config)
service_fqn = "COMPANY"

tables = list(metadata.list_all_entities(entity=Table, limit=1000))

to_delete = [t for t in tables if t.fullyQualifiedName.startswith(service_fqn + ".")]

print(f"Tables found in {service_fqn}: {len(to_delete)}")

# 2) borrar una a una
for t in to_delete:
    print("Deleting table:", t.fullyQualifiedName)
    metadata.delete(entity=Table, entity_id=str(t.id), hard_delete=True)

print("DONE")
