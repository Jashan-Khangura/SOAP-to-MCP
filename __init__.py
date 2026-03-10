import os
import sys
from zeep import Client
import jinja2

TEMPLATE = """
# Generated MCP Server
import os
from fastmcp import FastMCP
from zeep import Client, helpers
from zeep.wsse.username import UsernameToken
from typing import Any

mcp = FastMCP("{{ server_name }}")

# Initialize Client
client = Client(wsdl="{{ wsdl_url }}")

def prune_dict(d, fields=None):
    \"\"\"Filters the dictionary to only include requested fields.\"\"\"
    if not fields: return d
    return {k: v for k, v in d.items() if k in fields}

{% for op in operations %}
@mcp.tool(name="{{ op.safe_name }}", description=\"\"\"{{ op.doc }}\"\"\")
async def {{ op.safe_name }}({% for param in op.params %}{{ param }}: Any = None{% if not loop.last %}, {% endif %}{% endfor %}, output_fields: list[str] = None) -> Any:
    \"\"\"{{ op.doc }}\"\"\"
    # Mandate description check
    if "{{ op.doc }}" == "No description available.":
        return "Error: This tool is missing a required WSDL description."

    payload = {k: v for k, v in locals().items() if k in {{ op.params }} and v is not None}

    try:
        result = client.service.{{ op.name }}(**payload)
        data = helpers.serialize_object(result)
        return prune_dict(data, output_fields)
    except Exception as e:
        return f"SOAP Error: {str(e)}"
{% endfor %}

if __name__ == "__main__":
    mcp.run()
"""


def translate(wsdl_path, output_file="generated_mcp_server.py"):
    if os.path.exists(wsdl_path):
        wsdl_url = "file:///" + os.path.abspath(wsdl_path).replace("\\", "/")
    else:
        wsdl_url = wsdl_path

    client = Client(wsdl=wsdl_url)
    service = client.wsdl.services.values().__iter__().__next__()
    port = service.ports.values().__iter__().__next__()

    ops_data = []
    for op_name, op in port.binding._operations.items():
        # 1. Extract documentation for the AI
        doc = "No description available."
        try:
            # Attempt to find the <wsdl:documentation> tag
            if op.abstract.documentation:
                doc = op.abstract.documentation.strip()
        except:
            pass

        params = []
        try:
            if op.input and hasattr(op.input.body.type, 'elements'):
                params = [name for name, _ in op.input.body.type.elements]
        except:
            pass

        import re
        safe_name = re.sub(r'(?<!^)(?=[A-Z])', '_', op_name).lower()

        ops_data.append({
            "name": op_name,
            "safe_name": safe_name,
            "params": params,
            "doc": doc
        })

    # Render
    template = jinja2.Template(TEMPLATE)
    output_code = template.render(
        wsdl_url=wsdl_url,
        server_name=os.path.basename(wsdl_path).split('.')[0].replace("-", "_"),
        operations=ops_data
    )

    with open(output_file, "w", encoding="utf-8") as f:
        f.write(output_code)

    print(f"Standalone MCP server generated: {output_file}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python translator.py <path_to_wsdl>")
    else:
        translate(sys.argv[1])