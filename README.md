# TRITON-DMP: OpenMetadata Data Catalog Implementation

<!-- Pero el texto dice Apache 2.0 -->
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.9%2B-blue)](https://www.python.org/)
[![OpenMetadata](https://img.shields.io/badge/OpenMetadata-1.11.5-green)](https://open-metadata.org/)

Scripts used in the implementation of a metadata catalog system using OpenMetadata for research data management.

> **Disclaimer:** This repository contains the ETL scripts used in the TRITON-DMP project. OpenMetadata deployment configuration is not included, as it requires knowledge of your specific infrastructure. You will need to adapt endpoints, credentials, and file paths to match your environment.

## Overview

This repository contains the ETL scripts to populate an OpenMetadata-based metadata catalog.

**Key features:**
- Automated metadata extraction from REDCap data dictionaries
- PostgreSQL as intermediate storage layer
- OpenMetadata as metadata catalog with controlled vocabulary tagging

## Architecture

ARCHITECTURE IMAGE (pending)

## Project Structure

```
.
├── db_import/             # PostgreSQL data import scripts
│   ├── main.py            # Import data dictionaries to PostgreSQL
│   └── pyproject.toml     # Python dependencies
│
└── om_ingestion/          # OpenMetadata ingestion scripts  
    ├── main.py            # Metadata ingestion to OpenMetadata
    ├── remove_dbs_om.py   # Cleanup utilities
    └── pyproject.toml     # Python dependencies
```

## Configuration & Customization

Before running the scripts, you must configure the following parameters according to your infrastructure:

### 1. Database Configuration (`config.json`)

Create a `config.json` file in the root directory:
```json
{
    "POSTGRES_DBNAME": "your_database_name",
    "POSTGRES_USER": "your_username",
    "POSTGRES_PASSWORD": "your_password",
    "POSTGRES_HOST": "your_postgresql_host",
    "POSTGRES_PORT": "your_port",
    "POSTGRES_ENCODING": "UTF8"
}
```

Used in `db_import/main.py`

---

### 2. OpenMetadata API Configuration (`om_ingestion/main.py`)

#### **A) API Endpoint**

Locate and update the OpenMetadata server URL:
```python
openmetadata_url = "http://YOUR_OPENMETADATA_HOST:8585/api"
```

**Default:** `http://localhost:8585/api`  
**Change to:** Your OpenMetadata instance URL (e.g., `http://192.168.1.100:8585/api`)

#### **B) JWT Authentication Token**

You need a valid JWT token from your OpenMetadata instance.

**How to get your JWT token:**

1. Log in to OpenMetadata UI
2. Go to: **Settings** → **Bots** → **ingestion-bot** 
3. Copy the JWT token or generate a new one

Update the token in the script:
```python
jwt_token = "YOUR_OPENMETADATA_JWT_TOKEN_HERE"
```
Example:
```python
jwt_token = "eyJraWQiOiJHYjM4OWEtOWY3Ni1nZGpzLWE5MmotMDI0MmJrOTQzNTYiLC..."
```

#### **C) Database Service Name**

Update the database service name that appears in OpenMetadata:
```python
database_service_name = "YOUR_SERVICE_NAME"
```

Change to: Your institution/organization name

---

### 3. File Paths (`db_import/main.py`)

#### **A) Input Data Dictionary Path**

Update the path where your REDCap data dictionaries are stored:
```python
data_dict_folder = "/path/to/your/redcap/dictionaries/"
```

---

## Quick Start

### Prerequisites

- Python 3.9+
- Access to a running OpenMetadata instance
- Access to a PostgreSQL database
- REDCap data dictionary exports (CSV format)

### Usage

#### Step 1: Import Data to PostgreSQL
```bash
cd db_import
uv run main.py
```
**What it does:**
- Reads REDCap data dictionary CSV files
- Creates one PostgreSQL schema per project
- Imports variable definitions as relational tables

---

#### Step 2: Ingest Metadata to OpenMetadata

Prerequisites: Before running this step, you must configure a Database Service in OpenMetadata to connect to your PostgreSQL instance. Follow this tutorial: https://docs.open-metadata.org/v1.11.x/connectors/database/postgres

```bash
cd om_ingestion
uv run main.py
```

**What it does:**
- Connects to PostgreSQL databases created in Step 1
- Extracts metadata schemas
- Pushes metadata to OpenMetadata via API
- (Optional) Tags variables with controlled vocabularies

---

## Maintenance

**Cleanup databases:**
```bash
cd om_ingestion
uv run remove_dbs_om.py
```
**Warning:** This will delete all databases from the configured service in OpenMetadata.

---

## Troubleshooting

### "Connection refused" to PostgreSQL

- **Verify** `config.json` has correct host/port
- **Check** PostgreSQL is running and accessible
- **Firewall:** Ensure your port is open

### "Database service not found" in OpenMetadata

- **Check** `database_service_name` matches an existing service in OpenMetadata

---

## License

Licensed under the MIT License. See [LICENSE](LICENSE) for details.

OpenMetadata components are licensed under Apache 2.0 by Collate Inc.

## Related Projects

- [madmpy](https://github.com/msicilia/madmpy) - Python library for machine-actionable DMPs
- [OpenMetadata](https://github.com/open-metadata/OpenMetadata) - Open Source Data Catalog

## Contact

For questions about this implementation, please open an issue or send an email to: [alberto.ballesterosr@uah.es](mailto:alberto.ballesterosr@uah.es)

---

## Funding

This project is supported by FECYT (Fundación Española para la Ciencia y la Tecnología) under grant MDG-23-11625.
