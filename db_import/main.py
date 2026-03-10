import pandas as pd
from sqlalchemy import ForeignKeyConstraint, create_engine, Table, Column, MetaData, Integer, String, Float, Boolean
from sqlalchemy.exc import SQLAlchemyError
import psycopg2
import chardet
import os
import json
import xml.etree.ElementTree as ET
import re

print("Loading data config...")

with open('./config.json', 'r') as config_file:
    config_data = json.load(config_file)

# Common SQLAlchemy config
DB_USER = config_data.get('POSTGRES_USER')
DB_PASSWORD = config_data.get('POSTGRES_PASSWORD')
DB_HOST = config_data.get('POSTGRES_HOST')
DB_PORT = config_data.get('POSTGRES_PORT')
DB_ENCODING = config_data.get('POSTGRES_ENCODING')

# Directories
data_dir = 'XXXXXXXXXXXXXXXXXXXX'
data_xml = 'YYYYYYYYYYYYYYYYYYYY'
data_dir_sin_xml = 'ZZZZZZZZZZZZZZZZZZZZ'
sin_xml_counter = 9001

def process_dictionary(dict_path, csv_prefix, dbname):
    """Function to process a dictionary and create the database"""
    print(f"\nProcessing database: {dbname}")

    # Step 1: Create new database
    try:
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            dbname='postgres',
            user=DB_USER,
            password=DB_PASSWORD
        )
        conn.autocommit = True
        cursor = conn.cursor()
        cursor.execute(f"CREATE DATABASE {dbname}")
        cursor.close()
        conn.close()
        print(f"Database '{dbname}' created")
    except Exception as e:
        print(f"Could not create database '{dbname}': {e}")
        return False

    # Step 2: Connect to new DB
    try:
        engine = create_engine(
            f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{dbname}?client_encoding={DB_ENCODING}"
        )
        print("Connected to new database")
    except Exception as e:
        print(f"Error connecting to '{dbname}': {e}")
        return False

    # Step 3: Detect encoding
    print("Detecting encoding...")
    with open(dict_path, 'rb') as f:
        raw_data = f.read()
        encoding = chardet.detect(raw_data)['encoding']
    print(f"Detected encoding: {encoding}")

    # Step 4: Load data
    df = pd.read_csv(dict_path, encoding=encoding, sep=',')

    field_type_map = {
        'text': String,
        'calc': Float,
        'yesno': Float,
        'radio': String,
        'checkbox': String,
        'dropdown': String,
        'notes': String,
        'descriptive': String,
        'file': String,
        'truefalse': Boolean
    }

    try:
        metadata = MetaData()

        if "Form Name" not in df.columns:
            print("'Form Name' column not found in dictionary")
            return False

        table_names = df["Form Name"].drop_duplicates().tolist()
        print(f"Tables to create: {table_names}")

        for form_name in table_names:
            TABLE_NAME = form_name.lower().replace('_', ' ')
            filtered_rows = df[df['Form Name'] == form_name]
            name_columns = filtered_rows["Variable / Field Name"].tolist()
            type_columns = [field_type_map[t] for t in filtered_rows["Field Type"]]

            if "record_id" not in name_columns:
                name_columns.insert(0, "record_id")
                type_columns.insert(0, String)

            comments = filtered_rows.set_index("Variable / Field Name")["Field Note"].to_dict() if "Field Note" in filtered_rows.columns else {}

            columns = []
            for name, col_type in zip(name_columns, type_columns):
                comment = comments.get(name, None)
                columns.append(Column(name, col_type, primary_key=(name == "record_id")))

            Table(TABLE_NAME, metadata, *columns)
            print(f"Table '{TABLE_NAME}' defined")

        # Add foreign key relationships
        main_table_name = table_names[0].lower().replace('_', ' ')
        main_table = metadata.tables.get(main_table_name)

        if main_table is not None:
            for table in metadata.tables.values():
                if table.name != main_table_name and 'record_id' in table.columns.keys():
                    fk = ForeignKeyConstraint(
                        ['record_id'],
                        [f'{main_table_name}.record_id'],
                        name=f'fk_{table.name}_record_id'
                    )
                    table.append_constraint(fk)
                    print(f"Foreign key added to '{table.name}' -> '{main_table_name}.record_id'")
        else:
            print("No main table found for setting up foreign keys")

        metadata.create_all(engine)
        print("All tables created")
        return True

    except SQLAlchemyError as e:
        print(f"SQLAlchemy error: {e}")
        return False
    except Exception as e:
        print(f"General error: {e}")
        return False

# Dictionaries with XML
dict_files = [f for f in os.listdir(data_dir) if f.endswith('_dict.csv')]

for data_dictionary in dict_files:
    dict_path = os.path.join(data_dir, data_dictionary)
    csv_prefix = data_dictionary.replace('_dict.csv', '')

    # Read XML file to get database name
    xml_filename = f"{csv_prefix}_xml.xml"
    xml_path = os.path.join(data_xml, xml_filename)

    if not os.path.exists(xml_path):
        print(f"\nXML file '{xml_filename}' not found for '{csv_prefix}', skipping (will process in alternative folder if exists)...")
        continue

    try:
        tree = ET.parse(xml_path)
        root = tree.getroot()
        namespaces = {
            'redcap': 'https://projectredcap.org',
            'odm': 'http://www.cdisc.org/ns/odm/v1.3'
        }
        notes_elem = root.find('.//redcap:ProjectNotes', namespaces)
        if notes_elem is None or not notes_elem.text:
            print(f"\nTag <redcap:ProjectNotes> not found in {xml_filename}, assigning sequential code...")
            dbname = f"pi_{sin_xml_counter}"
            sin_xml_counter += 1
            print(f"Assigned database name: '{dbname}'")
        else:
            raw_dbname = notes_elem.text.strip()
            dbname = re.sub(r'[^0-9/_-]', '', raw_dbname).replace('/', '_').replace('-', '_')
            dbname = re.sub(r'_+', '_', dbname).strip('_')
            dbname = f'pi_{dbname}'
            print(f"\nDatabase name extracted from XML '{xml_filename}': {raw_dbname} -> '{dbname}'")
    except Exception as e:
        print(f"\nError reading XML '{xml_filename}': {e}, assigning sequential code...")
        dbname = f"pi_{sin_xml_counter}"
        sin_xml_counter += 1
        print(f"Assigned database name: '{dbname}'")

    process_dictionary(dict_path, csv_prefix, dbname)

# Dictionaries without XML
if os.path.exists(data_dir_sin_xml):
    dict_files_sin_xml = [f for f in os.listdir(data_dir_sin_xml) if f.endswith('_dict.csv')]

    for data_dictionary in dict_files_sin_xml:
        dict_path = os.path.join(data_dir_sin_xml, data_dictionary)
        csv_prefix = data_dictionary.replace('_dict.csv', '')

        print(f"\nProcessing '{csv_prefix}' from alternative folder, assigning sequential code...")
        dbname = f"pi_{sin_xml_counter}"
        sin_xml_counter += 1
        print(f"Assigned database name: '{dbname}'")

        process_dictionary(dict_path, csv_prefix, dbname)
else:
    print(f"\nAlternative folder '{data_dir_sin_xml}' not found, skipping...")

print("COMPLETED")