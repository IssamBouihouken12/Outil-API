import re
import xml.etree.ElementTree as ET
from xml.dom import minidom


def prettify_xml(elem):
    rough_string = ET.tostring(elem, encoding="utf-8")
    reparsed = minidom.parseString(rough_string)
    return reparsed.toprettyxml(indent="  ", encoding="UTF-8")


def safe_str(value):
    if value is None:
        return ""
    return str(value).strip()


def is_missing(value):
    return value is None or str(value).strip() == ""


def is_na_value(value):
    text = safe_str(value).lower()
    text = "".join(ch for ch in text if ch.isalnum())
    return text in {"", "na", "notapplicable", "nonapplicable"}


def add_string_prop(parent, prop_name, value, comment_label=None):
    if is_missing(value):
        label = comment_label or prop_name
        parent.append(ET.Comment(f" valeur manquante : {label} "))
        elem = ET.SubElement(parent, "stringProp", {"name": prop_name})
        elem.text = ""
        return elem

    elem = ET.SubElement(parent, "stringProp", {"name": prop_name})
    elem.text = safe_str(value)
    return elem


def add_request_body(args_collection, request_body):
    if is_missing(request_body):
        args_collection.append(ET.Comment(" valeur manquante : request_body "))
        http_arg = ET.SubElement(args_collection, "elementProp", {
            "name": "",
            "elementType": "HTTPArgument"
        })
        ET.SubElement(http_arg, "boolProp", {"name": "HTTPArgument.always_encode"}).text = "false"
        ET.SubElement(http_arg, "stringProp", {"name": "Argument.value"}).text = ""
        ET.SubElement(http_arg, "stringProp", {"name": "Argument.metadata"}).text = "="
        return

    http_arg = ET.SubElement(args_collection, "elementProp", {
        "name": "",
        "elementType": "HTTPArgument"
    })
    ET.SubElement(http_arg, "boolProp", {"name": "HTTPArgument.always_encode"}).text = "false"
    ET.SubElement(http_arg, "stringProp", {"name": "Argument.value"}).text = request_body
    ET.SubElement(http_arg, "stringProp", {"name": "Argument.metadata"}).text = "="


def add_header(headers_collection, name, value):
    header = ET.SubElement(headers_collection, "elementProp", {
        "name": "",
        "elementType": "Header"
    })
    ET.SubElement(header, "stringProp", {"name": "Header.name"}).text = name
    ET.SubElement(header, "stringProp", {"name": "Header.value"}).text = value
    return header


def is_token_api(api_title, path):
    text = f"{safe_str(api_title)} {safe_str(path)}".lower()
    return "token" in text


def is_yes_value(value):
    text = safe_str(value).lower()
    text = "".join(ch for ch in text if ch.isalnum())
    return text in {"yes", "y", "true", "1", "oui", "o"}


def add_token_json_extractor(parent):
    extractor = ET.SubElement(parent, "JSONPostProcessor", {
        "guiclass": "JSONPostProcessorGui",
        "testclass": "JSONPostProcessor",
        "testname": "JSON Extractor",
        "enabled": "true"
    })
    ET.SubElement(extractor, "stringProp", {"name": "JSONPostProcessor.referenceNames"}).text = "tokenNumber"
    ET.SubElement(extractor, "stringProp", {"name": "JSONPostProcessor.jsonPathExprs"}).text = "$.token"
    ET.SubElement(extractor, "stringProp", {"name": "JSONPostProcessor.match_numbers"}).text = ""
    ET.SubElement(extractor, "stringProp", {"name": "Scope.variable"}).text = "Token"
    ET.SubElement(extractor, "stringProp", {"name": "JSONPostProcessor.defaultValues"}).text = "NOT_FOUND"
    ET.SubElement(extractor, "boolProp", {"name": "JSONPostProcessor.compute_concat"}).text = "true"


def add_result_assertion_blocks(parent):
    extractor = ET.SubElement(parent, "JSONPostProcessor", {
        "guiclass": "JSONPostProcessorGui",
        "testclass": "JSONPostProcessor",
        "testname": "JSON Extractor"
    })
    ET.SubElement(extractor, "stringProp", {"name": "JSONPostProcessor.referenceNames"}).text = "resultID"
    ET.SubElement(extractor, "stringProp", {"name": "JSONPostProcessor.jsonPathExprs"}).text = "$.responseInfo.resultID"
    ET.SubElement(extractor, "stringProp", {"name": "JSONPostProcessor.match_numbers"}).text = "1"
    ET.SubElement(extractor, "stringProp", {"name": "Scope.variable"}).text = "Token"
    ET.SubElement(extractor, "stringProp", {"name": "JSONPostProcessor.defaultValues"}).text = "NOT_FOUND"
    ET.SubElement(extractor, "boolProp", {"name": "JSONPostProcessor.compute_concat"}).text = "true"
    ET.SubElement(parent, "hashTree")

    assertion = ET.SubElement(parent, "JSR223Assertion", {
        "guiclass": "TestBeanGUI",
        "testclass": "JSR223Assertion",
        "testname": "JSR223 Assertion"
    })
    ET.SubElement(assertion, "stringProp", {"name": "cacheKey"}).text = "true"
    ET.SubElement(assertion, "stringProp", {"name": "filename"}).text = ""
    ET.SubElement(assertion, "stringProp", {"name": "parameters"}).text = ""
    ET.SubElement(assertion, "stringProp", {"name": "script"}).text = """def resultID = vars.get("resultID")

if (resultID == "SystemError") {
	prev.setSucessful(true)
}"""
    ET.SubElement(assertion, "stringProp", {"name": "scriptLanguage"}).text = "groovy"


def normalize_variable_name(value):
    cleaned = clean_check_token(value)
    return cleaned.split()[0] if cleaned else ""


def clean_json_path(value):
    cleaned = safe_str(value).strip()
    cleaned = cleaned.strip("{}").strip()
    return cleaned.rstrip("}").strip()


def clean_check_token(value, force_upper=False):
    cleaned = safe_str(value).strip()
    cleaned = cleaned.strip("{}").strip()
    if "=" in cleaned:
        cleaned = cleaned.split("=", 1)[1].strip()
    cleaned = cleaned.strip("{}").strip()
    if force_upper:
        return cleaned.upper()
    return cleaned


def strip_wrapping_list(value):
    cleaned = safe_str(value).strip()
    if cleaned.startswith("[") and cleaned.endswith("]"):
        cleaned = cleaned[1:-1].strip()
    return cleaned


def json_path_reference_name(json_path):
    cleaned = clean_json_path(json_path)
    if not cleaned:
        return ""
    tail = cleaned.split(".")[-1]
    tail = re.sub(r"\[[^\]]*\]", "", tail).strip()
    tail = re.sub(r"[^A-Za-z0-9_]", "", tail)
    return tail


def parse_database_verification_variables(value):
    raw = strip_wrapping_list(value)
    if not raw or is_na_value(raw):
        return []

    if "," in raw and ";" in raw:
        raw = raw.split(",", 1)[1]

    paths = []
    for part in raw.split(";"):
        cleaned = clean_json_path(part)
        dollar_index = cleaned.find("$")
        if dollar_index >= 0:
            cleaned = cleaned[dollar_index:]
        if cleaned.startswith("$"):
            paths.append(cleaned)
    return paths


def parse_variables_check(value):
    raw = safe_str(value)
    if not raw:
        return {
            "request_variable": "",
            "response_reference": "",
            "response_json_path": "",
        }

    request_part, _, response_part = raw.partition(",")
    response_reference, _, response_json_path = response_part.partition(";")

    return {
        "request_variable": normalize_variable_name(request_part.strip()),
        "response_reference": clean_check_token(response_reference),
        "response_json_path": clean_json_path(response_json_path),
    }


def split_parameter_groups(value):
    raw = strip_wrapping_list(value)
    if not raw or is_na_value(raw):
        return []

    if ";" not in raw:
        return [raw]

    return [part.strip() for part in raw.split(";") if part.strip()]


def result_variable_name(api_title):
    compact = "".join(ch for ch in safe_str(api_title).lower() if ch.isalnum() or ch == "_")
    return f"{compact or 'api'}_DB"


def parse_parameters_check(value, fallback_result_variable=""):
    raw = safe_str(value)
    if not raw:
        return {
            "api_variable": "",
            "db_variable": "",
            "db_result_variable": safe_str(fallback_result_variable),
        }

    parts = [part.strip() for part in re.split(r"[;,]", raw) if part.strip()]

    return {
        "api_variable": clean_check_token(parts[0]) if len(parts) > 0 else "",
        "db_variable": clean_check_token(parts[1], force_upper=True) if len(parts) > 1 else "",
        "db_result_variable": clean_check_token(parts[2]) if len(parts) > 2 else safe_str(fallback_result_variable),
    }


def parse_parameters_check_list(value, fallback_result_variable=""):
    return [
        parsed for parsed in (
            parse_parameters_check(part, fallback_result_variable)
            for part in split_parameter_groups(value)
        )
        if parsed["api_variable"] and parsed["db_variable"] and parsed["db_result_variable"]
    ]


def groovy_suffix(value):
    cleaned = "".join(ch for ch in safe_str(value) if ch.isalnum() or ch == "_")
    if not cleaned:
        return "Variable"
    return cleaned[0].upper() + cleaned[1:]


def build_db_compare_assertion_script(api_variable, db_variable, db_result_variable):
    suffix = groovy_suffix(api_variable)
    return f"""// ========================================================
//  JSR223 Assertion - Compare API vs DB (Store as String)
// ========================================================
 
// Failure helper
def fail = {{ msg ->
    AssertionResult.setFailure(true)
    AssertionResult.setFailureMessage(msg)
    log.error(msg)
}}
 
// --------------------------------------------------------
// 2) API VALUES
// --------------------------------------------------------
//
def api{suffix} = vars.get('{api_variable}')?.trim()
 
// --------------------------------------------------------
// 3) RAW DB VALUE
// --------------------------------------------------------
def raw = vars.get('{db_result_variable}')
if (!raw) {{
    fail("La base de données ne retourne aucune valeur ({db_result_variable} est vide).")
    return
}}
 
raw = raw.trim()
raw = raw.replaceAll(/^\\[/, "").replaceAll(/\\]$/, "")
raw = raw.replaceAll(/^\\{{/, "").replaceAll(/\\}}$/, "")
 
// Build map of UPPERCASE → value
def map = [:]
raw.split(/\\s*,\\s*/).each {{ pair ->
    if (pair.contains('=')) {{
        def idx = pair.indexOf('=')
        def k = pair.substring(0, idx).trim().toUpperCase()
        def v = pair.substring(idx + 1).trim()
        map[k] = v
    }}
}}
 
// --------------------------------------------------------
// 5) EXTRACT DB VALUES (uppercase keys)
// --------------------------------------------------------
def db{suffix} = map['{db_variable}']?.trim()
 
// --------------------------------------------------------
// 6) COMPARE API vs DB
// --------------------------------------------------------
def mismatches = []
 
if (api{suffix} != db{suffix}) {{
    mismatches << "{suffix} : API='${{api{suffix}}}' vs DB='${{db{suffix}}}'"
}}
 
 
// --------------------------------------------------------
// 7) FINAL ASSERTION
// --------------------------------------------------------
if (!mismatches.isEmpty()) {{
    fail("Mismatch API vs DB → " + mismatches.join(" | "))
}} else {{
    AssertionResult.setFailure(false)
    log.info("DB vs API OK → {api_variable}=${{db{suffix}}}")
}}"""


def add_db_compare_assertion(parent, api_variable, db_variable, db_result_variable):
    if not api_variable or not db_variable or not db_result_variable:
        return False

    assertion = ET.SubElement(parent, "JSR223Assertion", {
        "guiclass": "TestBeanGUI",
        "testclass": "JSR223Assertion",
        "testname": "JSR223 Assertion",
        "enabled": "true"
    })
    ET.SubElement(assertion, "stringProp", {"name": "cacheKey"}).text = "true"
    ET.SubElement(assertion, "stringProp", {"name": "filename"}).text = ""
    ET.SubElement(assertion, "stringProp", {"name": "parameters"}).text = ""
    ET.SubElement(assertion, "stringProp", {"name": "script"}).text = build_db_compare_assertion_script(
        api_variable,
        db_variable,
        db_result_variable,
    )
    ET.SubElement(assertion, "stringProp", {"name": "scriptLanguage"}).text = "groovy"
    return True


def add_check_request_variable_postprocessor(parent, variable_name):
    if not variable_name:
        return False

    processor = ET.SubElement(parent, "JSR223PostProcessor", {
        "guiclass": "TestBeanGUI",
        "testclass": "JSR223PostProcessor",
        "testname": "JSR223 PostProcessor",
        "enabled": "true"
    })
    ET.SubElement(processor, "stringProp", {"name": "scriptLanguage"}).text = "groovy"
    ET.SubElement(processor, "stringProp", {"name": "parameters"}).text = ""
    ET.SubElement(processor, "stringProp", {"name": "filename"}).text = ""
    ET.SubElement(processor, "stringProp", {"name": "cacheKey"}).text = "true"
    ET.SubElement(processor, "stringProp", {"name": "script"}).text = f"""import groovy.json.JsonSlurper

def body = sampler.getArguments().getArgument(0).getValue()
def json = new JsonSlurper().parseText(body)

vars.put("{variable_name}", json.{variable_name}.toString())"""
    return True


def add_check_response_json_extractor(parent, reference_name, json_path):
    if not reference_name or not json_path:
        return False

    extractor = ET.SubElement(parent, "JSONPostProcessor", {
        "guiclass": "JSONPostProcessorGui",
        "testclass": "JSONPostProcessor",
        "testname": "JSON Extractor",
        "enabled": "true"
    })
    ET.SubElement(extractor, "stringProp", {"name": "JSONPostProcessor.referenceNames"}).text = reference_name
    ET.SubElement(extractor, "stringProp", {"name": "JSONPostProcessor.jsonPathExprs"}).text = json_path
    ET.SubElement(extractor, "stringProp", {"name": "JSONPostProcessor.match_numbers"}).text = "1"
    ET.SubElement(extractor, "stringProp", {"name": "Scope.variable"}).text = "Token"
    ET.SubElement(extractor, "stringProp", {"name": "JSONPostProcessor.defaultValues"}).text = "NOT_FOUND"
    ET.SubElement(extractor, "boolProp", {"name": "JSONPostProcessor.compute_concat"}).text = "true"
    return True


def add_database_json_extractors(parent, json_paths):
    added = 0
    for json_path in json_paths:
        reference_name = json_path_reference_name(json_path)
        if add_check_response_json_extractor(parent, reference_name, json_path):
            ET.SubElement(parent, "hashTree")
            added += 1
    return added


def get_jdbc_config(apis):
    for api in apis:
        config = api.get("jdbc_config") or {}
        if any(safe_str(config.get(key)) for key in ["db_url", "jdbc_driver", "db_username", "db_password"]):
            return config

    for api in apis:
        if safe_str(api.get("init_script")) or safe_str(api.get("command_check")) or api.get("database_verifications"):
            return api.get("jdbc_config") or {}

    return None


def add_jdbc_data_source(parent, config):
    data_source = safe_str(config.get("data_source")) or "OracleDB"

    jdbc = ET.SubElement(parent, "JDBCDataSource", {
        "guiclass": "TestBeanGUI",
        "testclass": "JDBCDataSource",
        "testname": "JDBC Connection Configuration FGB",
        "enabled": "true"
    })
    ET.SubElement(jdbc, "boolProp", {"name": "autocommit"}).text = "true"
    ET.SubElement(jdbc, "stringProp", {"name": "checkQuery"}).text = ""
    ET.SubElement(jdbc, "stringProp", {"name": "connectionAge"}).text = "5000"
    ET.SubElement(jdbc, "stringProp", {"name": "connectionProperties"}).text = ""
    ET.SubElement(jdbc, "stringProp", {"name": "dataSource"}).text = data_source
    ET.SubElement(jdbc, "stringProp", {"name": "dbUrl"}).text = safe_str(config.get("db_url"))
    ET.SubElement(jdbc, "stringProp", {"name": "driver"}).text = safe_str(config.get("jdbc_driver"))
    ET.SubElement(jdbc, "stringProp", {"name": "initQuery"}).text = ""
    ET.SubElement(jdbc, "boolProp", {"name": "keepAlive"}).text = "true"
    ET.SubElement(jdbc, "stringProp", {"name": "password"}).text = safe_str(config.get("db_password"))
    ET.SubElement(jdbc, "stringProp", {"name": "poolMax"}).text = "0"
    ET.SubElement(jdbc, "boolProp", {"name": "preinit"}).text = "false"
    ET.SubElement(jdbc, "stringProp", {"name": "timeout"}).text = "10000"
    ET.SubElement(jdbc, "stringProp", {"name": "transactionIsolation"}).text = "DEFAULT"
    ET.SubElement(jdbc, "stringProp", {"name": "trimInterval"}).text = "60000"
    ET.SubElement(jdbc, "stringProp", {"name": "username"}).text = safe_str(config.get("db_username"))


def add_jdbc_sampler(parent, api_title, query, config):
    data_source = safe_str(config.get("data_source")) or "OracleDB"

    sampler = ET.SubElement(parent, "JDBCSampler", {
        "guiclass": "TestBeanGUI",
        "testclass": "JDBCSampler",
        "testname": f"JDBC Request {api_title}"
    })
    ET.SubElement(sampler, "stringProp", {"name": "dataSource"}).text = data_source
    ET.SubElement(sampler, "stringProp", {"name": "query"}).text = safe_str(query)
    ET.SubElement(sampler, "stringProp", {"name": "queryArguments"}).text = ""
    ET.SubElement(sampler, "stringProp", {"name": "queryArgumentsTypes"}).text = ""
    ET.SubElement(sampler, "stringProp", {"name": "queryTimeout"}).text = ""
    ET.SubElement(sampler, "stringProp", {"name": "queryType"}).text = "Update Statement"
    ET.SubElement(sampler, "stringProp", {"name": "resultSetHandler"}).text = "Store as String"
    ET.SubElement(sampler, "stringProp", {"name": "resultSetMaxRows"}).text = ""
    ET.SubElement(sampler, "stringProp", {"name": "resultVariable"}).text = "result_DB"
    ET.SubElement(sampler, "stringProp", {"name": "variableNames"}).text = "result"


def add_jdbc_check_sampler(parent, api_title, query, config, result_variable):
    data_source = safe_str(config.get("data_source")) or "OracleDB"

    sampler = ET.SubElement(parent, "JDBCSampler", {
        "guiclass": "TestBeanGUI",
        "testclass": "JDBCSampler",
        "testname": f"JDBC Request {api_title} ",
        "enabled": "true"
    })
    ET.SubElement(sampler, "stringProp", {"name": "dataSource"}).text = data_source
    ET.SubElement(sampler, "stringProp", {"name": "queryType"}).text = "Select Statement"
    ET.SubElement(sampler, "stringProp", {"name": "query"}).text = safe_str(query)
    ET.SubElement(sampler, "stringProp", {"name": "queryArguments"}).text = ""
    ET.SubElement(sampler, "stringProp", {"name": "queryArgumentsTypes"}).text = ""
    ET.SubElement(sampler, "stringProp", {"name": "variableNames"}).text = ""
    ET.SubElement(sampler, "stringProp", {"name": "resultVariable"}).text = result_variable
    ET.SubElement(sampler, "stringProp", {"name": "queryTimeout"}).text = ""
    ET.SubElement(sampler, "stringProp", {"name": "resultSetMaxRows"}).text = ""
    ET.SubElement(sampler, "stringProp", {"name": "resultSetHandler"}).text = "Store as String"


def add_database_verification_samplers(parent, api_title, verification, config):
    query = "" if is_na_value(verification.get("query")) else safe_str(verification.get("query"))
    if not query:
        return 0

    parameters = parse_parameters_check_list(verification.get("parameters"), result_variable_name(api_title))
    if not parameters:
        add_jdbc_check_sampler(parent, api_title, query, config, result_variable_name(api_title))
        ET.SubElement(parent, "hashTree")
        return 1

    added = 0
    for parameter in parameters:
        add_jdbc_check_sampler(parent, api_title, query, config, parameter["db_result_variable"])
        jdbc_check_hash = ET.SubElement(parent, "hashTree")
        if add_db_compare_assertion(
            jdbc_check_hash,
            parameter["api_variable"],
            parameter["db_variable"],
            parameter["db_result_variable"],
        ):
            ET.SubElement(jdbc_check_hash, "hashTree")
        added += 1

    return added


def add_constant_timer(parent, delay):
    timer = ET.SubElement(parent, "ConstantTimer", {
        "guiclass": "ConstantTimerGui",
        "testclass": "ConstantTimer",
        "testname": "Constant Timer",
        "enabled": "true"
    })
    ET.SubElement(timer, "stringProp", {"name": "ConstantTimer.delay"}).text = safe_str(delay)


def add_http_sampler(
    parent,
    api,
    follow_redirects="false",
    auto_redirects="true",
):
    api_title = safe_str(api.get("api_title")) or "API Request"
    method = safe_str(api.get("method")).upper() or "POST"
    request_body = api.get("request_body", "")

    sampler = ET.SubElement(parent, "HTTPSamplerProxy", {
        "guiclass": "HttpTestSampleGui",
        "testclass": "HTTPSamplerProxy",
        "testname": api_title,
        "enabled": "true"
    })

    post_body_raw = "true" if method in ["POST", "PUT", "PATCH", "DELETE"] else "false"
    ET.SubElement(sampler, "boolProp", {"name": "HTTPSampler.postBodyRaw"}).text = post_body_raw

    args = ET.SubElement(sampler, "elementProp", {
        "name": "HTTPsampler.Arguments",
        "elementType": "Arguments"
    })
    args_collection = ET.SubElement(args, "collectionProp", {"name": "Arguments.arguments"})

    if method in ["POST", "PUT", "PATCH", "DELETE"]:
        add_request_body(args_collection, request_body)

    add_string_prop(sampler, "HTTPSampler.domain", api.get("domain"), "host")
    add_string_prop(sampler, "HTTPSampler.port", api.get("port"), "port")
    add_string_prop(sampler, "HTTPSampler.protocol", api.get("protocol"), "protocol")
    add_string_prop(sampler, "HTTPSampler.contentEncoding", "UTF-8", "contentEncoding")
    add_string_prop(sampler, "HTTPSampler.path", api.get("path"), "path")
    add_string_prop(sampler, "HTTPSampler.method", method, "method")

    ET.SubElement(sampler, "boolProp", {"name": "HTTPSampler.follow_redirects"}).text = follow_redirects
    ET.SubElement(sampler, "boolProp", {"name": "HTTPSampler.auto_redirects"}).text = auto_redirects
    ET.SubElement(sampler, "boolProp", {"name": "HTTPSampler.use_keepalive"}).text = "true"
    ET.SubElement(sampler, "boolProp", {"name": "HTTPSampler.DO_MULTIPART_POST"}).text = "false"
    ET.SubElement(sampler, "stringProp", {"name": "HTTPSampler.embedded_url_re"}).text = ""
    ET.SubElement(sampler, "stringProp", {"name": "HTTPSampler.connect_timeout"}).text = ""
    ET.SubElement(sampler, "stringProp", {"name": "HTTPSampler.response_timeout"}).text = ""

    return sampler


def add_content_headers(parent, content_type, include_authorization=False, manager_name="HTTP Header Manager"):
    header_manager = ET.SubElement(parent, "HeaderManager", {
        "guiclass": "HeaderPanel",
        "testclass": "HeaderManager",
        "testname": manager_name,
        "enabled": "true"
    })
    headers = ET.SubElement(header_manager, "collectionProp", {"name": "HeaderManager.headers"})
    add_header(headers, "Content-Type", safe_str(content_type) or "application/json")
    if include_authorization:
        add_header(headers, "Authorization", "Bearer ${tokenNumber}")
    return header_manager


def add_response_assertion(parent):
    assertion = ET.SubElement(parent, "ResponseAssertion", {
        "guiclass": "AssertionGui",
        "testclass": "ResponseAssertion",
        "testname": "Response Assertion",
        "enabled": "true"
    })
    collection = ET.SubElement(assertion, "collectionProp", {"name": "Asserion.test_strings"})
    ET.SubElement(collection, "stringProp", {"name": "49586"}).text = "200"
    ET.SubElement(assertion, "stringProp", {"name": "Assertion.custom_message"}).text = ""
    ET.SubElement(assertion, "stringProp", {"name": "Assertion.test_field"}).text = "Assertion.response_code"
    ET.SubElement(assertion, "boolProp", {"name": "Assertion.assume_success"}).text = "false"
    ET.SubElement(assertion, "intProp", {"name": "Assertion.test_type"}).text = "8"


def add_sample_save_config(parent, response_data="false", sampler_data="false", headers="false"):
    obj_prop = ET.SubElement(parent, "objProp")
    ET.SubElement(obj_prop, "name").text = "saveConfig"
    value = ET.SubElement(obj_prop, "value", {"class": "SampleSaveConfiguration"})
    for tag, text in [
        ("time", "true"),
        ("latency", "true"),
        ("timestamp", "true"),
        ("success", "true"),
        ("label", "true"),
        ("code", "true"),
        ("message", "true"),
        ("threadName", "true"),
        ("dataType", "true"),
        ("encoding", "false"),
        ("assertions", "true"),
        ("subresults", "true"),
        ("responseData", response_data),
        ("samplerData", sampler_data),
        ("xml", "false"),
        ("fieldNames", "true"),
        ("responseHeaders", headers),
        ("requestHeaders", headers),
        ("responseDataOnError", "false"),
        ("saveAssertionResultsFailureMessage", "true"),
        ("assertionsResultsToSave", "0"),
        ("bytes", "true"),
        ("sentBytes", "true"),
        ("url", "true"),
        ("threadCounts", "true"),
        ("idleTime", "true"),
        ("connectTime", "true"),
    ]:
        ET.SubElement(value, tag).text = text


def add_perf_result_collectors(parent, excel_base_name, api_title):
    aggregate = ET.SubElement(parent, "ResultCollector", {
        "guiclass": "StatVisualizer",
        "testclass": "ResultCollector",
        "testname": "Aggregate Report",
        "enabled": "false"
    })
    ET.SubElement(aggregate, "boolProp", {"name": "ResultCollector.error_logging"}).text = "false"
    add_sample_save_config(aggregate)
    ET.SubElement(aggregate, "stringProp", {"name": "filename"}).text = ""
    ET.SubElement(parent, "hashTree")

    writer = ET.SubElement(parent, "ResultCollector", {
        "guiclass": "SimpleDataWriter",
        "testclass": "ResultCollector",
        "testname": "Simple Data Writer",
        "enabled": "true"
    })
    ET.SubElement(writer, "boolProp", {"name": "ResultCollector.error_logging"}).text = "false"
    add_sample_save_config(writer)
    ET.SubElement(writer, "stringProp", {"name": "filename"}).text = (
        f"${{RESULTS_DIR}}\\{excel_base_name}\\results\\{api_title}\\_${{__time(YMDHMS)}}.jtl"
    )
    ET.SubElement(parent, "hashTree")


def add_perf_user_defined_variables(parent):
    args = ET.SubElement(parent, "Arguments", {
        "guiclass": "ArgumentsPanel",
        "testclass": "Arguments",
        "testname": "User Defined Variables",
        "enabled": "true"
    })
    collection = ET.SubElement(args, "collectionProp", {"name": "Arguments.arguments"})
    result_dir = ET.SubElement(collection, "elementProp", {
        "name": "RESULTS_DIR",
        "elementType": "Argument"
    })
    ET.SubElement(result_dir, "stringProp", {"name": "Argument.name"}).text = "RESULTS_DIR"
    ET.SubElement(result_dir, "stringProp", {"name": "Argument.value"}).text = ""
    ET.SubElement(result_dir, "stringProp", {"name": "Argument.metadata"}).text = "="


def get_token_api(apis):
    for api in apis:
        if is_token_api(api.get("api_title"), api.get("path")):
            return api
    return None


def get_performance_apis(apis):
    return [
        api for api in apis
        if is_yes_value(api.get("performance")) and not is_token_api(api.get("api_title"), api.get("path"))
    ]


def build_performance_jmx(apis, target_api, excel_base_name):
    token_api = get_token_api(apis)

    root = ET.Element("jmeterTestPlan", {
        "version": "1.2",
        "properties": "5.0",
        "jmeter": "5.4.3"
    })
    root_hash = ET.SubElement(root, "hashTree")

    testplan = ET.SubElement(root_hash, "TestPlan", {
        "guiclass": "TestPlanGui",
        "testclass": "TestPlan",
        "testname": "Test Plan",
        "enabled": "true"
    })
    ET.SubElement(testplan, "stringProp", {"name": "TestPlan.comments"}).text = ""
    ET.SubElement(testplan, "boolProp", {"name": "TestPlan.functional_mode"}).text = "false"
    ET.SubElement(testplan, "boolProp", {"name": "TestPlan.tearDown_on_shutdown"}).text = "true"
    ET.SubElement(testplan, "boolProp", {"name": "TestPlan.serialize_threadgroups"}).text = "false"
    user_vars = ET.SubElement(testplan, "elementProp", {
        "name": "TestPlan.user_defined_variables",
        "elementType": "Arguments",
        "guiclass": "ArgumentsPanel",
        "testclass": "Arguments",
        "testname": "Variables pré-définies",
        "enabled": "true"
    })
    ET.SubElement(user_vars, "collectionProp", {"name": "Arguments.arguments"})
    ET.SubElement(testplan, "stringProp", {"name": "TestPlan.user_define_classpath"}).text = ""

    testplan_hash = ET.SubElement(root_hash, "hashTree")
    thread_group = ET.SubElement(testplan_hash, "kg.apc.jmeter.threads.UltimateThreadGroup", {
        "guiclass": "kg.apc.jmeter.threads.UltimateThreadGroupGui",
        "testclass": "kg.apc.jmeter.threads.UltimateThreadGroup",
        "testname": "TEST PERF",
        "enabled": "true"
    })
    data = ET.SubElement(thread_group, "collectionProp", {"name": "ultimatethreadgroupdata"})
    schedule = ET.SubElement(data, "collectionProp", {"name": "-49686172"})
    for name, text in [("0", ""), ("48", "0"), ("0", ""), ("0", ""), ("0", "")]:
        ET.SubElement(schedule, "stringProp", {"name": name}).text = text
    loop = ET.SubElement(thread_group, "elementProp", {
        "name": "ThreadGroup.main_controller",
        "elementType": "LoopController",
        "guiclass": "LoopControlPanel",
        "testclass": "LoopController",
        "testname": "Loop Controller",
        "enabled": "true"
    })
    ET.SubElement(loop, "boolProp", {"name": "LoopController.continue_forever"}).text = "false"
    ET.SubElement(loop, "intProp", {"name": "LoopController.loops"}).text = "-1"
    ET.SubElement(thread_group, "stringProp", {"name": "ThreadGroup.on_sample_error"}).text = "continue"

    tg_hash = ET.SubElement(testplan_hash, "hashTree")

    once = ET.SubElement(tg_hash, "OnceOnlyController", {
        "guiclass": "OnceOnlyControllerGui",
        "testclass": "OnceOnlyController",
        "testname": "Once Only Controller",
        "enabled": "true"
    })
    once_hash = ET.SubElement(tg_hash, "hashTree")

    if token_api:
        add_http_sampler(once_hash, token_api, follow_redirects="true", auto_redirects="false")
        token_hash = ET.SubElement(once_hash, "hashTree")
        add_content_headers(token_hash, token_api.get("content_type"), include_authorization=False)
        ET.SubElement(token_hash, "hashTree")
        add_token_json_extractor(token_hash)
        ET.SubElement(token_hash, "hashTree")

    add_http_sampler(tg_hash, target_api, follow_redirects="true", auto_redirects="false")
    api_hash = ET.SubElement(tg_hash, "hashTree")
    add_content_headers(
        api_hash,
        target_api.get("content_type"),
        include_authorization=True,
        manager_name="HTTP Header Manager ",
    )
    ET.SubElement(api_hash, "hashTree")
    add_response_assertion(api_hash)
    ET.SubElement(api_hash, "hashTree")

    add_perf_result_collectors(tg_hash, excel_base_name, safe_str(target_api.get("api_title")) or "API")
    add_perf_user_defined_variables(tg_hash)

    return prettify_xml(root)


def build_jmx(apis):
    root = ET.Element("jmeterTestPlan", {
        "version": "1.2",
        "properties": "5.0",
        "jmeter": "5.6.3"
    })

    root_hash = ET.SubElement(root, "hashTree")

    testplan = ET.SubElement(root_hash, "TestPlan", {
        "guiclass": "TestPlanGui",
        "testclass": "TestPlan",
        "testname": "Test Plan",
        "enabled": "true"
    })

    ET.SubElement(testplan, "stringProp", {"name": "TestPlan.comments"}).text = ""
    ET.SubElement(testplan, "boolProp", {"name": "TestPlan.functional_mode"}).text = "false"
    ET.SubElement(testplan, "boolProp", {"name": "TestPlan.tearDown_on_shutdown"}).text = "true"
    ET.SubElement(testplan, "boolProp", {"name": "TestPlan.serialize_threadgroups"}).text = "false"

    user_vars = ET.SubElement(testplan, "elementProp", {
        "name": "TestPlan.user_defined_variables",
        "elementType": "Arguments",
        "guiclass": "ArgumentsPanel",
        "testclass": "Arguments",
        "enabled": "true"
    })
    ET.SubElement(user_vars, "collectionProp", {"name": "Arguments.arguments"})
    ET.SubElement(testplan, "stringProp", {"name": "TestPlan.user_define_classpath"}).text = ""

    testplan_hash = ET.SubElement(root_hash, "hashTree")

    thread_group = ET.SubElement(testplan_hash, "ThreadGroup", {
        "guiclass": "ThreadGroupGui",
        "testclass": "ThreadGroup",
        "testname": "Thread Group",
        "enabled": "true"
    })

    ET.SubElement(thread_group, "stringProp", {"name": "ThreadGroup.on_sample_error"}).text = "continue"

    main_controller = ET.SubElement(thread_group, "elementProp", {
        "name": "ThreadGroup.main_controller",
        "elementType": "LoopController",
        "guiclass": "LoopControlPanel",
        "testclass": "LoopController",
        "enabled": "true"
    })
    ET.SubElement(main_controller, "boolProp", {"name": "LoopController.continue_forever"}).text = "false"
    ET.SubElement(main_controller, "stringProp", {"name": "LoopController.loops"}).text = "1"

    ET.SubElement(thread_group, "stringProp", {"name": "ThreadGroup.num_threads"}).text = "1"
    ET.SubElement(thread_group, "stringProp", {"name": "ThreadGroup.ramp_time"}).text = "1"
    ET.SubElement(thread_group, "boolProp", {"name": "ThreadGroup.scheduler"}).text = "false"
    ET.SubElement(thread_group, "stringProp", {"name": "ThreadGroup.duration"}).text = ""
    ET.SubElement(thread_group, "stringProp", {"name": "ThreadGroup.delay"}).text = ""
    ET.SubElement(thread_group, "boolProp", {"name": "ThreadGroup.same_user_on_next_iteration"}).text = "true"

    tg_hash = ET.SubElement(testplan_hash, "hashTree")
    jdbc_config = get_jdbc_config(apis)

    if jdbc_config:
        add_jdbc_data_source(tg_hash, jdbc_config)
        ET.SubElement(tg_hash, "hashTree")

    for api in apis:
        api_title = safe_str(api.get("api_title")) or "API Request"
        method = safe_str(api.get("method")).upper() or "POST"
        domain = api.get("domain")
        port = api.get("port")
        protocol = api.get("protocol")
        path = api.get("path")
        content_type = api.get("content_type")
        request_body = api.get("request_body", "")
        init_script = "" if is_na_value(api.get("init_script")) else safe_str(api.get("init_script"))
        apply_checks = bool(api.get("apply_checks"))
        command_check = "" if is_na_value(api.get("command_check")) else safe_str(api.get("command_check"))
        check_variables = parse_variables_check(api.get("variables_check"))
        default_check_result_variable = result_variable_name(api_title)
        parameters_check = parse_parameters_check(api.get("parameters_check"), default_check_result_variable)
        database_verifications = list(api.get("database_verifications") or [])
        if apply_checks and command_check:
            database_verifications.append({
                "position": "after",
                "query": command_check,
                "variables": "",
                "parameters": api.get("parameters_check"),
            })
        before_verifications = [
            verification for verification in database_verifications
            if verification.get("position") == "before"
        ]
        after_verifications = [
            verification for verification in database_verifications
            if verification.get("position") != "before"
        ]

        if init_script:
            add_jdbc_sampler(tg_hash, api_title, init_script, api.get("jdbc_config") or jdbc_config or {})
            jdbc_sampler_hash = ET.SubElement(tg_hash, "hashTree")
            add_constant_timer(jdbc_sampler_hash, "2000")
            ET.SubElement(jdbc_sampler_hash, "hashTree")

        for verification in before_verifications:
            add_database_verification_samplers(
                tg_hash,
                api_title,
                verification,
                api.get("jdbc_config") or jdbc_config or {},
            )

        sampler = ET.SubElement(tg_hash, "HTTPSamplerProxy", {
            "guiclass": "HttpTestSampleGui",
            "testclass": "HTTPSamplerProxy",
            "testname": api_title,
            "enabled": "true"
        })

        post_body_raw = "true" if method in ["POST", "PUT", "PATCH", "DELETE"] else "false"
        ET.SubElement(sampler, "boolProp", {"name": "HTTPSampler.postBodyRaw"}).text = post_body_raw

        args = ET.SubElement(sampler, "elementProp", {
            "name": "HTTPsampler.Arguments",
            "elementType": "Arguments"
        })
        args_collection = ET.SubElement(args, "collectionProp", {"name": "Arguments.arguments"})

        if method in ["POST", "PUT", "PATCH", "DELETE"]:
            add_request_body(args_collection, request_body)

        add_string_prop(sampler, "HTTPSampler.domain", domain, "host")
        add_string_prop(sampler, "HTTPSampler.port", port, "port")
        add_string_prop(sampler, "HTTPSampler.protocol", protocol, "protocol")
        add_string_prop(sampler, "HTTPSampler.contentEncoding", "UTF-8", "contentEncoding")
        add_string_prop(sampler, "HTTPSampler.path", path, "path")
        add_string_prop(sampler, "HTTPSampler.method", method, "method")

        ET.SubElement(sampler, "boolProp", {"name": "HTTPSampler.follow_redirects"}).text = "false"
        ET.SubElement(sampler, "boolProp", {"name": "HTTPSampler.auto_redirects"}).text = "true"
        ET.SubElement(sampler, "boolProp", {"name": "HTTPSampler.use_keepalive"}).text = "true"
        ET.SubElement(sampler, "boolProp", {"name": "HTTPSampler.DO_MULTIPART_POST"}).text = "false"
        ET.SubElement(sampler, "stringProp", {"name": "HTTPSampler.embedded_url_re"}).text = ""
        ET.SubElement(sampler, "stringProp", {"name": "HTTPSampler.connect_timeout"}).text = ""
        ET.SubElement(sampler, "stringProp", {"name": "HTTPSampler.response_timeout"}).text = ""

        sampler_hash = ET.SubElement(tg_hash, "hashTree")

        header_manager = ET.SubElement(sampler_hash, "HeaderManager", {
            "guiclass": "HeaderPanel",
            "testclass": "HeaderManager",
            "testname": "HTTP Header Manager",
            "enabled": "true"
        })

        headers = ET.SubElement(header_manager, "collectionProp", {"name": "HeaderManager.headers"})
        header = add_header(headers, "Content-Type", "")

        if is_missing(content_type):
            headers.append(ET.Comment(" valeur manquante : content_type "))
        else:
            header.find("./stringProp[@name='Header.value']").text = safe_str(content_type)

        if not is_token_api(api_title, path):
            add_header(headers, "Authorization", "Bearer ${tokenNumber}")

        ET.SubElement(sampler_hash, "hashTree")

        if api_title == "TokenAuthentication":
            add_token_json_extractor(sampler_hash)
            ET.SubElement(sampler_hash, "hashTree")

        add_result_assertion_blocks(sampler_hash)
        ET.SubElement(sampler_hash, "hashTree")

        if apply_checks:
            if add_check_response_json_extractor(
                sampler_hash,
                check_variables["response_reference"],
                check_variables["response_json_path"],
            ):
                ET.SubElement(sampler_hash, "hashTree")

        for verification in database_verifications:
            add_database_json_extractors(
                sampler_hash,
                parse_database_verification_variables(verification.get("variables")),
            )

        add_constant_timer(sampler_hash, "4000")
        ET.SubElement(sampler_hash, "hashTree")

        for verification in after_verifications:
            add_database_verification_samplers(
                tg_hash,
                api_title,
                verification,
                api.get("jdbc_config") or jdbc_config or {},
            )

    result_collector = ET.SubElement(tg_hash, "ResultCollector", {
        "guiclass": "ViewResultsFullVisualizer",
        "testclass": "ResultCollector",
        "testname": "View Results Tree",
        "enabled": "true"
    })

    ET.SubElement(result_collector, "boolProp", {"name": "ResultCollector.error_logging"}).text = "false"

    obj_prop = ET.SubElement(result_collector, "objProp")
    ET.SubElement(obj_prop, "name").text = "saveConfig"

    value = ET.SubElement(obj_prop, "value", {"class": "SampleSaveConfiguration"})
    for tag, text in [
        ("time", "true"),
        ("latency", "true"),
        ("timestamp", "true"),
        ("success", "true"),
        ("label", "true"),
        ("code", "true"),
        ("message", "true"),
        ("threadName", "true"),
        ("dataType", "true"),
        ("encoding", "false"),
        ("assertions", "true"),
        ("subresults", "true"),
        ("responseData", "true"),
        ("samplerData", "true"),
        ("xml", "false"),
        ("fieldNames", "true"),
        ("responseHeaders", "true"),
        ("requestHeaders", "true"),
        ("responseDataOnError", "true"),
        ("saveAssertionResultsFailureMessage", "true"),
        ("assertionsResultsToSave", "0"),
        ("bytes", "true"),
        ("sentBytes", "true"),
        ("url", "true"),
        ("threadCounts", "true"),
        ("idleTime", "true"),
        ("connectTime", "true"),
    ]:
        ET.SubElement(value, tag).text = text

    ET.SubElement(result_collector, "stringProp", {"name": "filename"}).text = ""
    ET.SubElement(tg_hash, "hashTree")

    return prettify_xml(root)
