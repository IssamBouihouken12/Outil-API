import os
import re
import uuid
import json
import traceback
import zipfile
from datetime import datetime

from django.conf import settings
from django.http import JsonResponse
from rest_framework.decorators import api_view, parser_classes
from rest_framework.parsers import MultiPartParser, FormParser

from .models import JmxHistory
from .services.excel_parser import parse_excel_file
from .services.jmx_builder import build_jmx, build_performance_jmx, get_performance_apis


@api_view(["GET"])
def health_check(request):
    return JsonResponse({"message": "Backend JMX Generator OK"})


def sanitize_filename(value: str) -> str:
    if not value or not str(value).strip():
        return "generated_test_plan"

    cleaned = str(value).strip().replace(" ", "_").lower()
    cleaned = re.sub(r'[<>:"/\\|?*]+', "_", cleaned)
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")

    return cleaned or "generated_test_plan"


def safe_value(value, default=""):
    if value is None:
        return default
    return str(value).strip()


def get_history_generated_files(item):
    try:
        notes = json.loads(item.notes or "{}")
    except Exception:
        return []

    files = notes.get("generated_files") if isinstance(notes, dict) else []
    return files if isinstance(files, list) else []


def history_to_dict(item):
    return {
        "id": item.id,
        "name": item.name,
        "source_filename": item.source_filename,
        "jmx_filename": item.jmx_filename,
        "download_url": item.download_url,
        "payload_format": item.payload_format,
        "apis_count": item.apis_count,
        "notes": item.notes,
        "generated_files": get_history_generated_files(item),
        "created_at": item.created_at.isoformat(),
        "updated_at": item.updated_at.isoformat(),
    }


def parse_json_body(request):
    try:
        return json.loads(request.body.decode("utf-8") or "{}")
    except Exception:
        return {}


def get_history_jmx_path(item):
    filename = os.path.basename(safe_value(item.jmx_filename))
    if not filename:
        return None
    generated_dir = os.path.abspath(os.path.join(settings.MEDIA_ROOT, "generated"))
    candidate = os.path.abspath(os.path.join(generated_dir, filename))
    if not candidate.startswith(generated_dir + os.sep):
        return None
    return candidate


@api_view(["GET", "POST"])
def jmx_history(request):
    if request.method == "GET":
        queryset = JmxHistory.objects.all()
        name = safe_value(request.GET.get("name"))
        date_value = safe_value(request.GET.get("date"))

        if name:
            queryset = queryset.filter(name__icontains=name)

        if date_value:
            queryset = queryset.filter(created_at__date=date_value)

        return JsonResponse({
            "count": queryset.count(),
            "results": [history_to_dict(item) for item in queryset],
        })

    data = parse_json_body(request)
    name = safe_value(data.get("name"))

    if not name:
        return JsonResponse({"error": "Le nom est obligatoire."}, status=400)

    item = JmxHistory.objects.create(
        name=name,
        source_filename=safe_value(data.get("source_filename")),
        jmx_filename=safe_value(data.get("jmx_filename")),
        download_url=safe_value(data.get("download_url")),
        payload_format=safe_value(data.get("payload_format"), "json").lower(),
        apis_count=int(data.get("apis_count") or 0),
        notes=safe_value(data.get("notes")),
    )

    return JsonResponse(history_to_dict(item), status=201)


@api_view(["PUT", "PATCH", "DELETE"])
def jmx_history_detail(request, history_id):
    try:
        item = JmxHistory.objects.get(id=history_id)
    except JmxHistory.DoesNotExist:
        return JsonResponse({"error": "Historique introuvable."}, status=404)

    if request.method == "DELETE":
        item.delete()
        return JsonResponse({"message": "Historique supprimé avec succès."})

    data = parse_json_body(request)

    for field in [
        "name",
        "source_filename",
        "jmx_filename",
        "download_url",
        "payload_format",
        "notes",
    ]:
        if field in data:
            setattr(item, field, safe_value(data.get(field)))

    if "apis_count" in data:
        item.apis_count = int(data.get("apis_count") or 0)

    if not item.name:
        return JsonResponse({"error": "Le nom est obligatoire."}, status=400)

    item.save()
    return JsonResponse(history_to_dict(item))


@api_view(["GET", "PUT"])
def jmx_history_content(request, history_id):
    try:
        item = JmxHistory.objects.get(id=history_id)
    except JmxHistory.DoesNotExist:
        return JsonResponse({"error": "Historique introuvable."}, status=404)

    jmx_path = get_history_jmx_path(item)
    if not jmx_path:
        return JsonResponse({"error": "Aucun fichier JMX n'est associé à cet historique."}, status=400)

    if request.method == "GET":
        if not os.path.exists(jmx_path):
            return JsonResponse({"error": "Le fichier JMX est introuvable sur le disque."}, status=404)

        with open(jmx_path, "r", encoding="utf-8-sig") as f:
            content = f.read()

        return JsonResponse({
            "history": history_to_dict(item),
            "content": content,
        })

    data = parse_json_body(request)
    content = data.get("content")

    if content is None:
        return JsonResponse({"error": "Le contenu JMX est obligatoire."}, status=400)

    os.makedirs(os.path.dirname(jmx_path), exist_ok=True)
    with open(jmx_path, "w", encoding="utf-8", newline="") as f:
        f.write(str(content))

    item.save()
    return JsonResponse({
        "message": "Fichier JMX modifié avec succès.",
        "history": history_to_dict(item),
    })


def extract_operation_name(api):
    """
    Déduit le nom de l'opération SOAP.
    Priorité :
    1. champ operation_name si présent
    2. api_title nettoyé
    """
    operation_name = safe_value(api.get("operation_name"))
    if operation_name:
        return operation_name

    api_title = safe_value(api.get("api_title"), "operation")
    cleaned = re.sub(r"[^a-zA-Z0-9_]", "", api_title.replace(" ", ""))
    return cleaned or "operation"


def build_soap_xml(api):
    """
    Génère un body SOAP standard fixe, avec variables injectées
    depuis request_json + infos du CSV/prompt.
    """

    request_json = api.get("request_json") or {}
    operation_name = extract_operation_name(api)

    request_info = request_json.get("requestInfo", {}) if isinstance(request_json, dict) else {}

    request_uid = safe_value(request_info.get("requestUID"), "${__UUID()}")
    user_id = safe_value(request_info.get("userID"), "1602")
    request_date = safe_value(request_info.get("requestDate"), datetime.now().strftime("%Y-%m-%dT00:00:00"))

    bank_code = safe_value(request_json.get("bankCode"))
    client_code = safe_value(request_json.get("clientCode"))
    account_owner_type = safe_value(request_json.get("accountOwnerType"))
    account_owner_id = safe_value(request_json.get("accountOwnerId"))
    catalog_loyalty_product = safe_value(request_json.get("catalogLoyaltyProduct"))
    catalog_loyalty_product_version = safe_value(request_json.get("catalogLoyaltyProductVersion"))

    # Bloc KeyValues standard, configurable si données présentes
    keyvalues = request_json.get("keyValues") or request_json.get("KeyValues") or []
    keyvalues_xml = ""

    if isinstance(keyvalues, list) and keyvalues:
        for kv in keyvalues:
            key = safe_value(kv.get("key") or kv.get("Key"))
            data = safe_value(kv.get("data") or kv.get("Data"))
            kv_type = safe_value(kv.get("type") or kv.get("Type"))

            keyvalues_xml += f"""        <KeyValues>
          <Key>{key}</Key>
          <Data>{data}</Data>
          <Type>{kv_type}</Type>
        </KeyValues>
"""
    else:
        keyvalues_xml = """        <KeyValues>
          <Key>DATA</Key>
          <Data>n</Data>
          <Type></Type>
        </KeyValues>
"""

    soap_xml = f"""<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" xmlns:v1="http://v1.ws.provider.acp.com/">
  <soapenv:Header/>
  <soapenv:Body>
    <v1:{operation_name}>
      <arg0>
{keyvalues_xml}        <RequestInfo>
          <RequestUID>{request_uid}</RequestUID>
          <UserID>{user_id}</UserID>
          <RequestDate>{request_date}</RequestDate>
        </RequestInfo>
        <BankCode>{bank_code}</BankCode>
        <ClientCode>{client_code}</ClientCode>
        <AccountOwnerType>{account_owner_type}</AccountOwnerType>
        <AccountOwnerId>{account_owner_id}</AccountOwnerId>
        <CatalogLoyaltyProduct>{catalog_loyalty_product}</CatalogLoyaltyProduct>
        <CatalogLoyaltyProductVersion>{catalog_loyalty_product_version}</CatalogLoyaltyProductVersion>
      </arg0>
    </v1:{operation_name}>
  </soapenv:Body>
</soapenv:Envelope>"""

    return soap_xml


@api_view(["POST"])
@parser_classes([MultiPartParser, FormParser])
def generate_jmx(request):
    try:
        uploaded_file = request.FILES.get("file")

        if not uploaded_file:
            return JsonResponse(
                {"error": "Aucun fichier n'a été reçu."},
                status=400
            )

        filename = uploaded_file.name.lower()

        if not filename.endswith((".xlsx", ".xlsm", ".csv")):
            return JsonResponse(
                {"error": "Format non supporté. Veuillez importer un fichier .xlsx, .xlsm ou .csv."},
                status=400
            )

        payload_format = (request.data.get("payload_format") or "json").strip().lower()
        override_host = safe_value(request.data.get("host"))
        override_port = safe_value(request.data.get("port"))
        override_path = safe_value(request.data.get("path"))

        uploads_dir = os.path.join(settings.MEDIA_ROOT, "uploads")
        generated_dir = os.path.join(settings.MEDIA_ROOT, "generated")

        os.makedirs(uploads_dir, exist_ok=True)
        os.makedirs(generated_dir, exist_ok=True)

        input_filename = f"{uuid.uuid4().hex}_{uploaded_file.name}"
        input_path = os.path.join(uploads_dir, input_filename)

        with open(input_path, "wb+") as destination:
            for chunk in uploaded_file.chunks():
                destination.write(chunk)

        try:
            apis = parse_excel_file(input_path)
        except zipfile.BadZipFile:
            return JsonResponse(
                {"error": "Le fichier envoyé n'est pas un vrai fichier Excel .xlsx/.xlsm valide."},
                status=400
            )
        except UnicodeDecodeError:
            return JsonResponse(
                {"error": "Le fichier CSV n'a pas pu être lu avec l'encodage attendu."},
                status=400
            )

        if not apis:
            return JsonResponse(
                {"error": "Aucune ligne exploitable trouvée dans le fichier importé."},
                status=400
            )

        generation_message = (
            f"Génération d'un fichier JMX en {payload_format.upper()} "
            f"avec host='{override_host or 'depuis fichier'}', "
            f"port='{override_port or 'depuis fichier'}', "
            f"path='{override_path or 'depuis fichier'}'."
        )

        for api in apis:
            if override_host:
                api["domain"] = override_host

            if override_port:
                api["port"] = override_port

            if override_path:
                api["path"] = override_path

            # méthode : uniquement depuis le fichier
            api["method"] = safe_value(api.get("method"), "POST").upper()
            if api["method"] not in {"GET", "POST", "PUT", "PATCH", "DELETE"}:
                api["method"] = "POST"

            if payload_format == "xml":
                api["content_type"] = "text/xml; charset=UTF-8"
                api["request_body"] = safe_value(api.get("request_body")) or build_soap_xml(api)
            else:
                api["content_type"] = safe_value(api.get("content_type"), "application/json")
                api["request_body"] = safe_value(api.get("request_body")) or json.dumps(
                    api.get("request_json", {}),
                    indent=2,
                    ensure_ascii=False
                )

            api["generation_message"] = generation_message

        jmx_content = build_jmx(apis)

        source_name = os.path.splitext(uploaded_file.name)[0]
        base_name = sanitize_filename(source_name)
        output_filename = f"{base_name}.jmx"
        output_path = os.path.join(generated_dir, output_filename)

        with open(output_path, "wb") as f:
            f.write(jmx_content)

        generated_files = [{
            "type": "automation",
            "api": "",
            "filename": output_filename,
            "download_url": f"/media/generated/{output_filename}",
        }]

        package_download_url = f"/media/generated/{output_filename}"
        history = JmxHistory.objects.create(
            name=base_name,
            source_filename=uploaded_file.name,
            jmx_filename=output_filename,
            download_url=package_download_url,
            payload_format=payload_format,
            apis_count=len(apis),
            notes=json.dumps({"generated_files": generated_files}, ensure_ascii=False),
        )

        performance_apis = get_performance_apis(apis)
        for perf_api in performance_apis:
            perf_api_name = safe_value(perf_api.get("api_title"), "api")
            perf_base_name = sanitize_filename(perf_api_name)
            perf_filename = f"{base_name}_perf_{perf_base_name}.jmx"
            perf_output_path = os.path.join(generated_dir, perf_filename)
            perf_content = build_performance_jmx(apis, perf_api, base_name)

            with open(perf_output_path, "wb") as f:
                f.write(perf_content)

            generated_files.append({
                "type": "performance",
                "api": perf_api_name,
                "filename": perf_filename,
                "download_url": f"/media/generated/{perf_filename}",
            })

            package_filename = f"{base_name}_jmx_files.zip"
            package_path = os.path.join(generated_dir, package_filename)
            with zipfile.ZipFile(package_path, "w", zipfile.ZIP_DEFLATED) as archive:
                for generated_file in generated_files:
                    filename = os.path.basename(generated_file["filename"])
                    archive.write(os.path.join(generated_dir, filename), arcname=filename)

            package_download_url = f"/media/generated/{package_filename}"
            history.download_url = package_download_url
            history.notes = json.dumps({"generated_files": generated_files}, ensure_ascii=False)
            history.save(update_fields=["download_url", "notes", "updated_at"])

        return JsonResponse({
            "message": "Fichier JMX généré avec succès.",
            "download_url": package_download_url,
            "apis_count": len(apis),
            "apis": apis,
            "saved_file": output_filename,
            "generated_files": generated_files,
            "performance_files_count": len(performance_apis),
            "generation_message": generation_message,
            "history": history_to_dict(history),
        })

    except Exception as e:
        print("ERREUR generate_jmx :")
        print(traceback.format_exc())

        return JsonResponse(
            {
                "error": f"Erreur interne lors de la génération du fichier JMX : {str(e)}",
                "details": traceback.format_exc(),
            },
            status=500
        )
