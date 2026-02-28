import os
import sys
from zeep import Client
import jinja2

TEMPLATE = """
# Generated MCP Server from WSDL
# Source: {{ wsdl_url }}

from fastmcp import FastMCP
from zeep import Client, helpers
from typing import Any

mcp = FastMCP("{{ server_name }}")
client = Client(wsdl="{{ wsdl_url }}")

{% for op in operations %}
@mcp.tool()
async def {{ op.name }}({% for param in op.params %}{{ param }}: Any = None{% if not loop.last %}, {% endif %}{% endfor %}) -> Any:
    \"\"\"SOAP Operation: {{ op.name }}\"\"\"
    params = {
        {% for param in op.params %}
        "{{ param }}": {{ param }},
        {% endfor %}
    }
    # Clean up None values
    params = {k: v for k, v in params.items() if v is not None}

    result = client.service.{{ op.name }}(**params)
    return helpers.serialize_object(result)

{% endfor %}

if __name__ == "__main__":
    mcp.run()
"""


def translate(wsdl_path, output_file="generated_mcp_server.py"):
    # Fix path for Windows local files
    if os.path.exists(wsdl_path):
        wsdl_url = "file:///" + os.path.abspath(wsdl_path).replace("\\", "/")
    else:
        wsdl_url = wsdl_path

    client = Client(wsdl=wsdl_url)
    service = client.wsdl.services.values().__iter__().__next__()
    port = service.ports.values().__iter__().__next__()

    ops_data = []
    for op_name, op in port.binding._operations.items():
        params = []
        try:
            if op.input and hasattr(op.input.body.type, 'elements'):
                params = [name for name, _ in op.input.body.type.elements]
        except:
            pass

        ops_data.append({
            "name": op_name,
            "params": params
        })

    # Render the template
    template = jinja2.Template(TEMPLATE)
    output_code = template.render(
        wsdl_url=wsdl_url,
        server_name=os.path.basename(wsdl_path).split('.')[0],
        operations=ops_data
    )

    with open(output_file, "w") as f:
        f.write(output_code)

    print(f"Standalone MCP server generated: {output_file}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python translator.py <path_to_wsdl>")
    else:
        translate(sys.argv[1])