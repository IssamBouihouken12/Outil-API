import os
import csv
import json
import re
import unicodedata
from openpyxl import load_workbook


EXPECTED_COLUMNS = [
    "api_title",
    "api",
    "description",
    "method",
    "host",
    "server_name_or_ip",
    "server name or ip",
    "port",
    "port_number",
    "port number",
    "protocol",
    "path",
    "api_path",
    "api path",
    "content_type",
    "request",
    "request_json",
    "expected_response",
    "script_init",
    "init_script",
    "database_url",
    "jdbc_driver_class",
    "username",
    "password",
    "apply_checks",
    "command_check",
    "variables_check",
    "parameters_check",
    "database_verification_before",
    "database_verification_before_variables",
    "database_verification_before_parameters",
    "database_verification_after",
    "database_verification_variables",
    "database_verification_parameters",
    "performance",
]


HEADER_ALIASES = {
    "api": "api_title",
    "api title": "api_title",
    "api_title": "api_title",
    "name": "api_title",
    "method": "method",
    "http request": "method",
    "server name or ip": "host",
    "server_name_or_ip": "host",
    "server": "host",
    "host": "host",
    "port number": "port",
    "port_number": "port",
    "port": "port",
    "protocol": "protocol",
    "api path": "path",
    "api_path": "path",
    "path": "path",
    "request": "request_body",
    "body data": "request_body",
    "body": "request_body",
    "request_json": "request_json",
    "response": "expected_response",
    "responce body": "expected_response",
    "response body": "expected_response",
    "expected_response": "expected_response",
    "content type": "content_type",
    "content_type": "content_type",
    "description": "description",
    "script init": "init_script",
    "init script": "init_script",
    "initialization script": "init_script",
    "initialisation script": "init_script",
    "database verification": "database_verification",
    "database url": "db_url",
    "db url": "db_url",
    "jdbc url": "db_url",
    "jdbc driver class": "jdbc_driver",
    "jdbc driver clas": "jdbc_driver",
    "jdbc driver": "jdbc_driver",
    "driver class": "jdbc_driver",
    "driver": "jdbc_driver",
    "username": "db_username",
    "user name": "db_username",
    "db username": "db_username",
    "password": "db_password",
    "db password": "db_password",
    "apply checks": "apply_checks",
    "apply check": "apply_checks",
    "apply_checks": "apply_checks",
    "command check": "command_check",
    "command_check": "command_check",
    "check command": "command_check",
    "variables check": "variables_check",
    "variable check": "variables_check",
    "variables_check": "variables_check",
    "parameters check": "parameters_check",
    "parameter check": "parameters_check",
    "parameters_check": "parameters_check",
    "parametres check": "parameters_check",
    "parametre check": "parameters_check",
    "database verification before": "database_verification_before",
    "database verification bedfore": "database_verification_before",
    "database verification before variables": "database_verification_before_variables",
    "database verification bedfore variables": "database_verification_before_variables",
    "database verification before parameters": "database_verification_before_parameters",
    "database verification after": "database_verification_after",
    "database verification variables": "database_verification_variables",
    "database verification parameters": "database_verification_parameters",
    "performance": "performance",
    "perf": "performance",
    "test performance": "performance",
    "performance test": "performance",
}

JDBC_METADATA_KEYS = {
    "db_url",
    "jdbc_driver",
    "db_username",
    "db_password",
    "data_source",
    "datasource",
}


def normalize_header(value):
    if value is None:
        return ""
    text = str(value).strip().lower()
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def canonical_header(value):
    normalized = normalize_header(value)
    return HEADER_ALIASES.get(normalized, normalized.replace(" ", "_"))


def parse_json_safely(value):
    if value is None or str(value).strip() == "":
        return {}

    raw = str(value).strip()

    try:
        return json.loads(raw)
    except Exception:
        return {}


def clean_cell(value):
    if value is None:
        return ""
    return str(value).strip()


def is_na_value(value):
    text = clean_cell(value).lower()
    text = re.sub(r"[\s./_-]+", "", text)
    return text in {"", "na", "n/a".replace("/", ""), "notapplicable", "nonapplicable"}


def clean_script(value):
    if is_na_value(value):
        return ""
    return clean_cell(value)


def is_yes_value(value):
    text = clean_cell(value).lower()
    text = re.sub(r"[\s./_-]+", "", text)
    return text in {"yes", "y", "true", "1", "oui", "o"}


def find_sql_script(values):
    for value in values:
        text = clean_cell(value)
        if is_na_value(text):
            continue
        if re.search(r"\b(update|insert|delete|select|merge)\b", text, flags=re.IGNORECASE):
            return text
    return ""


def find_parameters_check(values):
    for value in values:
        text = clean_cell(value)
        if is_na_value(text):
            continue
        normalized = normalize_header(text)
        if "variable api" in normalized and "variable db" in normalized:
            return text
    return ""


def database_verification_key(header):
    normalized = normalize_header(header)
    match = re.match(
        r"database verification (before|bedfore|after)(?: (variables|parameters))?(?: (\d+))?$",
        normalized,
    )
    if not match:
        match = re.match(
            r"database verification (variables|parameters)(?: (\d+))?$",
            normalized,
        )
        if not match:
            return None
        field = match.group(1)
        index = match.group(2) or "1"
        return "after", index, field

    position = "before" if match.group(1) in {"before", "bedfore"} else "after"
    field = match.group(2) or "query"
    index = match.group(3) or ("0" if position == "before" else "1")
    return position, index, field


def extract_database_verifications(headers, row):
    grouped = {}

    for index, header in enumerate(headers):
        key = database_verification_key(header)
        if not key:
            continue

        position, group_index, field = key
        value = row[index] if index < len(row) else None
        group_key = (position, group_index)
        grouped.setdefault(group_key, {
            "position": position,
            "query": "",
            "variables": "",
            "parameters": "",
        })

        if field == "query":
            grouped[group_key]["query"] = clean_script(value)
        elif field == "variables":
            grouped[group_key]["variables"] = clean_cell(value)
        elif field == "parameters":
            grouped[group_key]["parameters"] = clean_cell(value)

    verifications = []
    for key in sorted(grouped.keys(), key=lambda item: (0 if item[0] == "before" else 1, int(item[1]) if item[1].isdigit() else 0)):
        verification = grouped[key]
        if clean_script(verification.get("query")):
            verifications.append(verification)

    return verifications


def empty_jdbc_config():
    return {
        "db_url": "",
        "jdbc_driver": "",
        "db_username": "",
        "db_password": "",
        "data_source": "OracleDB",
    }


def merge_jdbc_value(config, key, value):
    cleaned = clean_cell(value)
    if cleaned:
        config[key] = cleaned


def extract_jdbc_config_from_rows(rows):
    config = empty_jdbc_config()

    for row in rows:
        if not row:
            continue

        cells = list(row)
        for index, cell_value in enumerate(cells):
            key = canonical_header(cell_value)
            next_value = cells[index + 1] if index + 1 < len(cells) else None

            if key == "db_url":
                merge_jdbc_value(config, "db_url", next_value)
            elif key == "jdbc_driver":
                merge_jdbc_value(config, "jdbc_driver", next_value)
            elif key == "db_username":
                merge_jdbc_value(config, "db_username", next_value)
            elif key == "db_password":
                merge_jdbc_value(config, "db_password", next_value)
            elif key in {"data_source", "datasource"}:
                merge_jdbc_value(config, "data_source", next_value)

    return config


def has_jdbc_config(config):
    return any(config.get(key) for key in ["db_url", "jdbc_driver", "db_username", "db_password"])


def is_jdbc_metadata_row(row):
    if not row:
        return False
    populated = [cell for cell in row if clean_cell(cell)]
    if not populated:
        return False
    first_key = canonical_header(populated[0])
    return first_key in JDBC_METADATA_KEYS


def build_api_record(sheet_name, row_data):
    request_body = row_data.get("request_body")
    if request_body is None:
        request_body = row_data.get("request_json")

    return {
        "sheet_name": sheet_name,
        "api_title": clean_cell(row_data.get("api_title")),
        "description": clean_cell(row_data.get("description")),
        "method": clean_cell(row_data.get("method")).upper(),
        "domain": clean_cell(row_data.get("host")),
        "port": clean_cell(row_data.get("port")),
        "protocol": clean_cell(row_data.get("protocol")),
        "path": clean_cell(row_data.get("path")),
        "content_type": clean_cell(row_data.get("content_type")) or "application/json",
        "request_body": clean_cell(request_body),
        "request_json": parse_json_safely(row_data.get("request_json")),
        "expected_response": parse_json_safely(row_data.get("expected_response")),
        "raw_notes": clean_cell(row_data.get("raw_notes")),
        "raw_entities": clean_cell(row_data.get("raw_entities")),
        "raw_status": clean_cell(row_data.get("raw_status")),
        "raw_category": clean_cell(row_data.get("raw_category")),
        "init_script": clean_script(row_data.get("init_script")),
        "jdbc_config": row_data.get("jdbc_config") or empty_jdbc_config(),
        "apply_checks": is_yes_value(row_data.get("apply_checks")),
        "command_check": clean_script(row_data.get("command_check")),
        "variables_check": clean_cell(row_data.get("variables_check")),
        "parameters_check": clean_cell(row_data.get("parameters_check")),
        "database_verifications": row_data.get("database_verifications") or [],
        "performance": clean_cell(row_data.get("performance")),
    }


def looks_like_header_row(row):
    canonical = [canonical_header(cell) for cell in row]
    expected = {
        canonical_header(col)
        for col in EXPECTED_COLUMNS
    }
    hits = sum(1 for col in canonical if col in expected)
    return hits >= 3


def parse_excel_with_headers(ws, sheet_name, jdbc_config=None):
    apis = []
    jdbc_config = jdbc_config or empty_jdbc_config()
    rows = list(ws.iter_rows(values_only=True))

    if not rows:
        return apis

    headers = [canonical_header(h) for h in rows[0]]
    header_index = {name: idx for idx, name in enumerate(headers) if name}

    for row in rows[1:]:
        if not row or all(cell is None or str(cell).strip() == "" for cell in row):
            continue
        if is_jdbc_metadata_row(row):
            continue

        def val(col_name):
            idx = header_index.get(col_name)
            if idx is None:
                return None
            return row[idx] if idx < len(row) else None

        row_data = {
            "api_title": val("api_title"),
            "description": val("description"),
            "method": val("method"),
            "host": val("host"),
            "port": val("port"),
            "protocol": val("protocol"),
            "path": val("path"),
            "content_type": val("content_type"),
            "request_body": val("request_body"),
            "request_json": val("request_json"),
            "expected_response": val("expected_response"),
            "init_script": val("init_script"),
            "apply_checks": val("apply_checks"),
            "command_check": val("command_check"),
            "variables_check": val("variables_check"),
            "parameters_check": val("parameters_check"),
            "performance": val("performance"),
            "database_verifications": extract_database_verifications(rows[0], row),
            "jdbc_config": jdbc_config,
        }

        row_values = list(row)
        if not row_data["init_script"]:
            row_data["init_script"] = find_sql_script(row_values)
        if not row_data["parameters_check"]:
            row_data["parameters_check"] = find_parameters_check(row_values)

        if not any(clean_cell(row_data.get(key)) for key in ["api_title", "method", "path", "request_body", "init_script", "command_check", "parameters_check"]):
            continue

        apis.append(build_api_record(sheet_name, row_data))

    return apis


def parse_excel_positional(rows, sheet_name, jdbc_config=None):
    """
    Format métier détecté :
    col 0 = api_title
    col 1 = description
    col 2 = category/type
    col 3 = status
    col 4 = method
    col 5 = notes / validation
    col 6 = request_json
    col 7 = expected_response
    col 8 = entities / champs
    """
    apis = []
    jdbc_config = jdbc_config or empty_jdbc_config()

    for row in rows:
        if not row or all(cell is None or str(cell).strip() == "" for cell in row):
            continue
        if is_jdbc_metadata_row(row):
            continue

        row = list(row)

        def cell(i):
            return row[i] if i < len(row) else None

        row_data = {
            "api_title": cell(0),
            "description": cell(1),
            "raw_category": cell(2),
            "raw_status": cell(3),
            "method": cell(4),
            "raw_notes": cell(5),
            "request_json": cell(6),
            "expected_response": cell(7),
            "raw_entities": cell(8),

            # champs absents dans ton fichier actuel
            "host": "",
            "port": "",
            "path": "",
            "content_type": "application/json",
            "init_script": find_sql_script(row),
            "apply_checks": "",
            "command_check": "",
            "variables_check": "",
            "parameters_check": find_parameters_check(row),
            "database_verifications": [],
            "performance": "",
            "jdbc_config": jdbc_config,
        }

        if not any(clean_cell(row_data.get(key)) for key in ["api_title", "method", "path", "request_json", "init_script"]):
            continue

        apis.append(build_api_record(sheet_name, row_data))

    return apis


def parse_excel_sheets(file_path):
    wb = load_workbook(file_path, data_only=True)
    apis = []

    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        rows = list(ws.iter_rows(values_only=True))

        if not rows:
            continue

        first_row = rows[0]
        jdbc_config = extract_jdbc_config_from_rows(rows)

        if looks_like_header_row(first_row):
            apis.extend(parse_excel_with_headers(ws, sheet_name, jdbc_config))
        else:
            apis.extend(parse_excel_positional(rows, sheet_name, jdbc_config))

    return apis


def parse_csv_with_headers(reader):
    apis = []

    normalized_fields = {
        field: canonical_header(field) for field in reader.fieldnames if field
    }

    for row in reader:
        if not row:
            continue

        values = [v for v in row.values() if v is not None]
        if not values or all(str(v).strip() == "" for v in values):
            continue

        normalized_row = {}
        for original_key, value in row.items():
            normalized_key = normalized_fields.get(original_key)
            if normalized_key:
                normalized_row[normalized_key] = value

        apis.append(build_api_record("CSV", normalized_row))

    return apis


def parse_csv_positional(file_path, encoding):
    apis = []

    with open(file_path, mode="r", encoding=encoding, newline="") as csv_file:
        sample = csv_file.read(4096)
        csv_file.seek(0)

        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=";,|\t")
        except Exception:
            dialect = csv.excel
            dialect.delimiter = ";"

        reader = csv.reader(csv_file, dialect)

        for row in reader:
            if not row or all(str(cell).strip() == "" for cell in row if cell is not None):
                continue

            def cell(i):
                return row[i] if i < len(row) else None

            row_data = {
                "api_title": cell(0),
                "description": cell(1),
                "raw_category": cell(2),
                "raw_status": cell(3),
                "method": cell(4),
                "raw_notes": cell(5),
                "request_json": cell(6),
                "expected_response": cell(7),
                "raw_entities": cell(8),

                "host": "",
                "port": "",
                "path": "",
                "content_type": "application/json",
                "apply_checks": "",
                "command_check": "",
                "variables_check": "",
                "parameters_check": "",
                "database_verifications": [],
                "performance": "",
            }

            apis.append(build_api_record("CSV", row_data))

    return apis


def parse_csv_file(file_path):
    encodings_to_try = ["utf-8-sig", "utf-8", "cp1252", "latin-1"]

    for encoding in encodings_to_try:
        try:
            with open(file_path, mode="r", encoding=encoding, newline="") as csv_file:
                sample = csv_file.read(4096)
                csv_file.seek(0)

                try:
                    dialect = csv.Sniffer().sniff(sample, delimiters=";,|\t")
                except Exception:
                    dialect = csv.excel
                    dialect.delimiter = ";"

                reader = csv.reader(csv_file, dialect)
                first_row = next(reader, None)

                if not first_row:
                    return []

                csv_file.seek(0)

                if looks_like_header_row(first_row):
                    dict_reader = csv.DictReader(csv_file, dialect=dialect)
                    return parse_csv_with_headers(dict_reader)
                else:
                    return parse_csv_positional(file_path, encoding)

        except UnicodeDecodeError:
            continue

    raise UnicodeDecodeError("csv", b"", 0, 1, "Impossible de décoder le fichier CSV")


def parse_excel_file(file_path):
    extension = os.path.splitext(file_path)[1].lower()

    if extension in [".xlsx", ".xlsm"]:
        return parse_excel_sheets(file_path)

    if extension == ".csv":
        return parse_csv_file(file_path)

    return []
