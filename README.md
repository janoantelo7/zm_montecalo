# zm_moontecalo — Requisitos de Blender

Para trabajar en los assets 3D de este proyecto (`zm_moontecalo` / Call of Duty: Black Ops III) en **Blender 5.1+** (probado en Blender 5.3.1), es necesario tener instalados y activados los siguientes **2 addons**:

## 1. Blender Lab MCP (Oficial)
Permite conectar un cliente/agente MCP (como Antigravity) con la instancia activa de Blender.

- **Repositorio oficial**: https://projects.blender.org/lab/blender_mcp
- **Documentación / Setup**: https://www.blender.org/lab/mcp-server/ | https://projects.blender.org/lab/blender_mcp/wiki/Setup
- **Instalación del addon en Blender**:
  - Instalar la extensión oficial `MCP` (`blender_mcp_addon`) en Blender (`Edit → Preferences → Get Extensions` o arrastrando desde la web oficial).
  - En `Edit → Preferences → Add-ons`, buscar **MCP**, activarlo y pulsar **Start MCP Server** (opcionalmente marcar **Auto Start**).
- **Configuración del servidor MCP (`mcp_config.json`)**:
  ```json
  {
    "mcpServers": {
      "blender": {
        "command": "uvx",
        "args": [
          "--from",
          "git+https://projects.blender.org/lab/blender_mcp.git#subdirectory=mcp",
          "blender-mcp"
        ]
      }
    }
  }
  ```

## 2. pv_blender_cod
Addon para importar y exportar modelos (`XModel`) y animaciones (`XAnim`) de Call of Duty compatible con Blender 3, 4 y 5.

- **Repositorio**: https://github.com/prov3ntus/pv_blender_cod
- **Release**: https://github.com/prov3ntus/pv_blender_cod/releases/latest (`_pv_blender_cod.zip`)
- **Instalación en Blender**:
  1. Descargar `_pv_blender_cod.zip` desde la última release (sin descomprimir).
  2. En Blender: `Edit → Preferences → Add-ons → Install from Disk...` y seleccionar `_pv_blender_cod.zip`.
  3. Activar **pv_blender_cod** en la lista de addons (asegurarse de desactivar cualquier otro addon antiguo de Blender-CoD como `io_scene_cod` para evitar conflictos).
