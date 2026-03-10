import csv
import os
import pandas as pd
import sys
import excel_reader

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
from metadata.generated.schema.api.data.createTable import CreateTableRequest
from metadata.generated.schema.type.entityReference import EntityReference
from metadata.generated.schema.security.client.openMetadataJWTClientConfig import (
    OpenMetadataJWTClientConfig,
)
from metadata.generated.schema.entity.data.table import Table
from metadata.ingestion.ometa.mixins.patch_mixin_utils import (
    PatchOperation,
)

# TAGS
from metadata.generated.schema.api.classification.createTag import CreateTagRequest
from metadata.generated.schema.api.classification.createClassification import (
    CreateClassificationRequest,
)
from metadata.generated.schema.entity.classification.tag import Tag
from metadata.generated.schema.entity.classification.classification import (
    Classification,
)

from metadata.ingestion.models.table_metadata import ColumnDescription, ColumnTag
from metadata.generated.schema.type.tagLabel import (
    TagLabel,
    TagSource,
    LabelType,
    State,
)

# Server configuration
server_config = OpenMetadataConnection(
    hostPort="http://localhost:8585/api",
    authProvider=AuthProvider.openmetadata,
    securityConfig=OpenMetadataJWTClientConfig(
        jwtToken="XXXXXXXXXXXXXXXX",
    ),
)

metadata = OpenMetadata(server_config)
databaseService_name = "COMPANY"

assert metadata.health_check(), "Connection error"

# Get DB Services
def getDBServices():
    services = metadata.list_entities(DatabaseService)
    for service in services.entities:
        print(service.fullyQualifiedName)


# List all DBs from COMPANY service
def getDBs():
    databases = metadata.list_entities(
        entity=Database, params={"service": databaseService_name}
    )
    # for db in databases.entities:
    #     print(f"- {db.name.root}")
    return databases

# For each DB obtain `public` schema
def getSchemas(databases):
    db_schemas = []

    for db in databases.entities:
        fqn_schema = f"{databaseService_name}.{db.name.root}.public"

        schema = metadata.get_by_name(entity=DatabaseSchema, fqn=fqn_schema)

        if schema:
            db_schemas.append(fqn_schema)
            print(f"Schema 'public' found: {fqn_schema}")
        else:
            print(f"Schema 'public' not found")
    return db_schemas

def getTables(db_schema):

    table_list = []
    tables = metadata.list_entities(entity=Table, params={"databaseSchema": db_schema})

    for table in tables.entities:
        table_list.append(table.fullyQualifiedName.root)
        print(f" - {table.name.root} ({table.fullyQualifiedName.root})")
    print(50 * "-")

    return table_list

# Lookup table / Schema
def find_services_for_db(db_name: str):
    services = metadata.list_entities(DatabaseService).entities

    for service in services:
        service_name = service.name.root

        # Listar bases de datos del servicio actual
        databases = metadata.list_entities(Database, params={"service": service_name})

        for db in databases.entities:
            if db.name.root == db_name:
                db_fqn = db.fullyQualifiedName.root

                # Buscar el schema 'public' dentro de esta base
                schemas = metadata.list_entities(
                    DatabaseSchema, params={"database": db_fqn}
                ).entities

                public_schema_fqn = None
                for schema in schemas:
                    if schema.name.root == "public":
                        public_schema_fqn = schema.fullyQualifiedName.root
                        break

                return {
                    "service": service_name,
                    "database": db.name.root,
                    "database_fqn": db_fqn,
                    "public_schema_fqn": public_schema_fqn,
                }

    return None


####### CLASSIFICATIONS ------------------------------------------------------------------------------

# Aux function for loading vocabulary / vocabulary codes & descriptions
def loadVocabs(file_path, grouped=False):
    sheet = excel_reader.loadExcel(file_path)
    columns = ["RedCap Variable Name", "ID", "Vocab", "Name"]
    data = excel_reader.extract_data(sheet, columns)

    if not grouped:
        vocabs = excel_reader.get_unique_values(data, "Vocab")
        return vocabs
    else:
        vocab_to_id_name = {}
        for row in data:
            vocab = row["Vocab"]
            id_ = row["ID"]
            name = row.get("Name", "")

            if vocab is None or (
                isinstance(vocab, str)
                and (vocab.strip().lower() == "null" or vocab.strip() == "")
            ):
                continue

            if vocab not in vocab_to_id_name:
                vocab_to_id_name[vocab] = {}

            vocab_to_id_name[vocab][id_] = name

        return vocab_to_id_name

# Create classification
def createClassification(file_path):

    vocabs = loadVocabs(file_path)

    for vocab in vocabs:
        classification_request = CreateClassificationRequest(
            name=vocab, description=f"{vocab} classification"
        )
        try:
            metadata.create_or_update(classification_request)
        except Exception as error:
            print(f"ERROR: {error}")
            sys.exit()
        finally:
            print(f"Classification {vocab} successfully created!")

# Get classification
def getClassifications():
    classifications = metadata.list_entities(Classification)
    for classification in classifications.entities:
        print(classification.fullyQualifiedName.root)

# getClassifications()

# Check if classification exists
def checkClassification(classification):
    if metadata.get_by_name(entity=Classification, fqn=classification):
        print(f"Classification {classification} exists!")
    else:
        print(f"Classification {classification} does not exists!")

######## TAGS ------------------------------------------------------------------------------

# Create Tag
def createTags(file_path):
    vocab_ids = loadVocabs(file_path, grouped=True)

    for vocab, id_name_dict in vocab_ids.items():
        for id_, name in id_name_dict.items():
            if not id_ or not name or str(name).strip().lower() == "null":
                continue  # Skip invalid entries

            tag_request = CreateTagRequest(
                classification=vocab,
                name=str(id_),
                description=name,
                displayName=f"{name} ({id_})",
            )
            metadata.create_or_update(tag_request)

def allTags():
    tags = metadata.list_entities(Tag)
    for tag in tags.entities:
        print(tag.fullyQualifiedName)

# Match Tags
def matchTags(schema, file_path):
    # Load data from Excel
    sheet = excel_reader.loadExcel(file_path)
    columns = ["RedCap Variable Name", "ID", "Vocab"]
    data = excel_reader.extract_data(sheet, columns)

    redcap_to_tag = {}
    for row in data:
        redcap_var = row["RedCap Variable Name"]
        tag_id = row["ID"]
        vocab = row["Vocab"]

        if redcap_var is None or (
            isinstance(redcap_var, str) and redcap_var.strip().lower() in ["", "null"]
        ):
            continue
        if tag_id is None or (
            isinstance(tag_id, str) and tag_id.strip().lower() in ["", "null"]
        ):
            continue
        if vocab is None or (
            isinstance(vocab, str) and vocab.strip().lower() in ["", "null"]
        ):
            continue

        redcap_to_tag[redcap_var.strip()] = {
            "id": str(tag_id),
            "vocab": vocab,
        }

    schema = find_services_for_db(schema)["public_schema_fqn"]
    tables = getTables(schema)

    for table_fqn in tables:
        table = metadata.get_by_name(entity=Table, fqn=table_fqn)

        for column in table.columns:
            col_name = column.name.root  # Nombre real de la columna

            if col_name in redcap_to_tag:
                tag_info = redcap_to_tag[col_name]
                tag_fqn = f"{tag_info['vocab']}.{tag_info['id']}"
                column_fqn = f"{table_fqn}.{col_name}"

                column_tag = ColumnTag(
                    column_fqn=column_fqn,
                    tag_label=TagLabel(
                        tagFQN=tag_fqn,
                        source=TagSource.Classification,
                        labelType=LabelType.Manual,
                        state=State.Confirmed,
                    ),
                )

                metadata.patch_column_tags(
                    table=table, column_tags=[column_tag], operation=PatchOperation.ADD
                )

                print(f"Tag {tag_fqn} applied to column {column_fqn}")

# Get Tags from table
def getTags(table_fqn):
    table = metadata.get_by_name(
        entity=Table, fqn=table_fqn, fields=["columns", "tags"]
    )
    for col in table.columns:
        print(
            f"Tags: {[tag.tagFQN for tag in col.tags]} in column {col.name}"
        ) if col.tags else None

# Verify if tag exists
def checkTag(tag_fqn):
    # tag = metadata.get_by_name(entity=Tag, fqn="SNOMED.Tag2")
    tag = metadata.get_by_name(entity=Tag, fqn=tag_fqn)
    if tag:
        print(f"Tag '{tag.fullyQualifiedName}' exists in OpenMetadata")

######## DESCRIPTIONS ------------------------------------------------------------------------------

# Update column descriptions
def update_columns_desc(file_path, sep):
    df = pd.read_csv(file_path, sep=sep, keep_default_na=False)

    schema = "".join(
        os.path.splitext(os.path.basename(file_path))[0].removesuffix("_dict").lower()
    )
    schema = find_services_for_db(schema)["public_schema_fqn"]

    field_labels = df["Field Label"].tolist()
    variables = df["Variable / Field Name"].fillna("").tolist()

    column_map = {v.strip().lower(): l or "" for v, l in zip(variables, field_labels)}

    tables = getTables(schema)
    print("TABLES:", tables)

    for table_fqn in tables:
        table = metadata.get_by_name(entity=Table, fqn=table_fqn)
        column_descriptions = []

        for col in table.columns:
            if col.name.root in column_map:
                description_text = column_map[col.name.root]

                column_descriptions.append(
                    ColumnDescription(
                        column_fqn=f"{table_fqn}.{col.name.root}",
                        description=basic.Markdown(description_text),
                    )
                )

        if column_descriptions:
            print(f"Updating descriptions for {table_fqn}")
            metadata.patch_column_descriptions(
                table=table,
                column_descriptions=column_descriptions,
                force=True,  # force even column has description
            )
