<#
.SYNOPSIS
    Valida scripts/GDT, enlaza (EN + ES), despliega al juego base y lanza zm_montecalo.

.DESCRIPTION
    Herramienta todo-en-uno para el equipo de zm_montecalo (Windows PowerShell 5.1+):
      1. Comprueba el separador decimal de Windows (avisa si es ',' porque snd_convert.exe falla;
         -Link precompila el sonido con cultura invariante para esquivarlo).
      2. Valida todos los .gsc/.csc en scripts/zm/:
         - Prohibe el operador ternario (? :) fuera de comentarios y cadenas.
         - Exige que toda llamada a PrintLn(...) vaya dentro de un devblock /# ... #/.
         - Comprueba que .csc no llame a Earthquake(...) global con 5 parametros.
         - Verifica que cada .gsc/.csc de scripts/zm/ este registrado en zone_source/zm_montecalo.zone.
      3. Valida zm_montecalo_assets.gdt:
         - Detecta duplicados simultaneos entre <BO3_ROOT>\source_data\ y usermaps\zm_montecalo\source_data\.
         - Detecta valores prohibidos ("BulletCollisionLOD" "LOD0" o "compressionMethod" "compressed").
      4. Opcionalmente sincroniza zm_montecalo.map entre repo y <BO3_ROOT>\map_source\zm\ (-SyncMap).
      5. Regenera automaticamente texturas .tif (y sonidos .wav en -Link) faltantes en texture_assets\zm_montecalo\
         (tools/entorno/gen_fence_wood.py --only-textures, tools/bar_interior/gen_bar_textures.py) antes de enlazar.
      6. Opcionalmente actualiza gdtdb (-UpdateGdt), compila BSP+NavMesh (-CompileMap),
         enlaza en ingles y espanol (-Link; con -CleanXpak o automatico si supera -MaxXpakMB
         compacta zm_montecalo.xpak para evitar que crezca hasta 4 GiB), copia zone\ a la
         carpeta real del juego (-Deploy) y lanza BlackOps3.exe (-Launch).

.EXAMPLE
    .\tools\build_and_deploy.ps1 -ValidateOnly
    Solo ejecuta todas las validaciones sin tocar archivos ni compilar.

.EXAMPLE
    .\tools\build_and_deploy.ps1 -UpdateGdt -Link -Deploy
    Valida, actualiza GDTDB, enlaza EN + ES y copia zone\ a Call of Duty Black Ops III\.

.EXAMPLE
    .\tools\build_and_deploy.ps1 -Link -Deploy -Launch
    Enlaza EN + ES, despliega y arranca el mapa in-game con +devmap zm_montecalo.

.EXAMPLE
    .\tools\build_and_deploy.ps1 -Deploy -LaunchMenu
    Despliega zone\ y abre BlackOps3.exe en el menu principal (sin +devmap) para probar
    la tarjeta del mapa, previewimage.png y loadingimage.png desde Zombies -> Cambiar mapa.

.EXAMPLE
    .\tools\build_and_deploy.ps1 -SyncMap FromBO3 -ValidateOnly
    Copia el .map editado en Radiant desde <BO3_ROOT>\map_source\zm\ hacia el repo antes de commitear.
#>

[CmdletBinding()]
param(
    [switch]$ValidateOnly,
    [switch]$SkipValidate,
    [ValidateSet("None", "FromBO3", "ToBO3")]
    [string]$SyncMap = "None",
    [switch]$CompileMap,
    [switch]$UpdateGdt,
    [switch]$Link,
    [switch]$CleanXpak,
    [int]$MaxXpakMB = 2500,
    [string[]]$Languages = @("english", "spanish"),
    [switch]$Deploy,
    [switch]$Launch,
    [switch]$LaunchMenu,
    [string]$MapName = "zm_montecalo",
    [string]$ModToolsRoot = "",
    [string]$GameRoot = "",
    [int]$SndConvertTimeoutSec = 180,
    [int]$SndConvertRetries = 3
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

# ---------------------------------------------------------------------------
# Resolucion de rutas
# ---------------------------------------------------------------------------
function Test-PathSafe {
    param([string]$PathToCheck)
    try {
        return (Test-Path -LiteralPath $PathToCheck)
    } catch {
        return $false
    }
}

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = (Resolve-Path (Join-Path $ScriptDir "..")).Path

if ([string]::IsNullOrWhiteSpace($ModToolsRoot)) {
    $ModToolsRoot = [System.IO.Path]::GetFullPath((Join-Path $RepoRoot "..\.."))
}

if ([string]::IsNullOrWhiteSpace($GameRoot)) {
    $SteamCommon = Split-Path -Parent $ModToolsRoot
    $CandidateGameRoot = Join-Path $SteamCommon "Call of Duty Black Ops III"
    if (Test-PathSafe (Join-Path $CandidateGameRoot "BlackOps3.exe")) {
        $GameRoot = $CandidateGameRoot
    } elseif (Test-PathSafe (Join-Path $ModToolsRoot "BlackOps3.exe")) {
        $GameRoot = $ModToolsRoot
    } else {
        $GameRoot = $CandidateGameRoot
    }
}

$RepoMapPath = Join-Path $RepoRoot "map_source\zm\$MapName.map"
$Bo3MapPath = Join-Path $ModToolsRoot "map_source\zm\$MapName.map"
$RepoGdtPath = Join-Path $RepoRoot "source_data\${MapName}_assets.gdt"
$Bo3GdtPath = Join-Path $ModToolsRoot "source_data\${MapName}_assets.gdt"
$ZoneFilePath = Join-Path $RepoRoot "zone_source\$MapName.zone"
$ScriptsDir = Join-Path $RepoRoot "scripts\zm"
$TextureAssetsDir = Join-Path $ModToolsRoot "texture_assets\$MapName"
$LinkerExe = Join-Path $ModToolsRoot "bin\linker_modtools.exe"
$GdtDbExe = Join-Path $ModToolsRoot "gdtdb\gdtdb.exe"
$SourceZoneDir = Join-Path $RepoRoot "zone"
$TargetZoneDir = Join-Path $GameRoot "usermaps\$MapName\zone"
$GameExe = Join-Path $GameRoot "BlackOps3.exe"

# Registro de generadores procedurales de texturas .tif (ver AGENTS.md).
# Si un generador deja de usarse, eliminar tanto el script como su entrada aqui.
$TextureGenerators = @(
    @{
        Name    = "Valla de madera (gen_fence_wood.py)"
        Script  = "tools\entorno\gen_fence_wood.py"
        Args    = @("--only-textures")
        Outputs = @(
            "mc_img_fence_wood_c.tif",
            "mc_img_fence_wood_dark_c.tif",
            "mc_img_fence_wire_c.tif"
        )
    },
    @{
        Name    = "Mural, damero y falso techo del Bar (gen_bar_textures.py)"
        Script  = "tools\bar_interior\gen_bar_textures.py"
        Args    = @()
        Outputs = @(
            "mc_img_bar_mural_c.tif",
            "mc_img_bar_checker_c.tif",
            "mc_img_bar_ceiling_c.tif",
            "mc_img_bar_ceiling_bath_c.tif",
            "mc_img_bar_ceiling_n.tif"
        )
    },
    @{
        Name    = "Cartel de meta (cartel_meta_texturas.py)"
        Script  = "tools\entorno\cartel_meta_texturas.py"
        Args    = @()
        Outputs = @(
            "mc_img_meta_trim_c.tif",
            "mc_img_meta_trim_n.tif",
            "mc_img_meta_trim_g.tif",
            "mc_img_meta_panel_c.tif",
            "mc_img_meta_panel_n.tif",
            "mc_img_meta_panel_g.tif",
            "mc_img_meta_panel_e.tif",
            "mc_img_meta_screen_c.tif",
            "mc_img_meta_screen_e.tif"
        )
    },
    @{
        Name    = "Wunderfizz (gen_wunderfizz.py)"
        Script  = "tools\entorno\gen_wunderfizz.py"
        Args    = @("--only-textures")
        Outputs = @(
            "mc_img_wfizz_c.tif",
            "mc_img_wfizz_n.tif",
            "mc_img_wfizz_g.tif",
            "mc_img_wfizz_orb_on_c.tif",
            "mc_img_wfizz_sign_on_c.tif"
        )
    },
    @{
        Name    = "Farolas y focos LED (gen_farolas.py)"
        Script  = "tools\entorno\gen_farolas.py"
        Args    = @("--only-textures")
        Outputs = @(
            "mc_img_farola_steel_c.tif",
            "mc_img_farola_housing_c.tif",
            "mc_img_farola_led_on_c.tif",
            "mc_img_farola_led_off_c.tif"
        )
    },
    @{
        # Necesita Blender (unos minutos). Los XMODEL_BIN si estan en el repo; aqui solo faltan las texturas.
        Name    = "Torres y carteles del kartodromo (gen_circuit_props.py)"
        Script  = "tools\blender\gen_circuit_props.py"
        Args    = @()
        Outputs = @(
            "mc_img_circuit_trim_c.tif",
            "mc_img_circuit_trim_n.tif",
            "mc_img_circuit_trim_g.tif",
            "mc_img_circuit_signs_c.tif",
            "mc_img_circuit_signs_n.tif",
            "mc_img_circuit_signs_g.tif",
            "mc_img_flood_lens_on_c.tif",
            "mc_img_flood_lens_off_c.tif"
        )
    },
    @{
        Name    = "Troncos carretera oeste (gen_north_road.py)"
        Script  = "tools\entorno\gen_north_road.py"
        Args    = @("--only-textures")
        Outputs = @(
            "mc_img_log_bark_c.tif",
            "mc_img_log_end_c.tif"
        )
    },
    @{
        Name    = "Puente oxidado (gen_bridge.py)"
        Script  = "tools\entorno\gen_bridge.py"
        Args    = @("--only-textures")
        Outputs = @(
            "mc_img_bridge_rust_c.tif",
            "mc_img_bridge_deck_c.tif",
            "mc_img_bridge_mesh_c.tif",
            "mc_img_bridge_gate_c.tif"
        )
    },
    @{
        Name    = "Reloj del Pack-a-Punch (gen_pap_clock.py)"
        Script  = "tools\teletransportador\gen_pap_clock.py"
        Args    = @("--only-textures")
        Outputs = @(
            "mc_img_pap_clock_face_c.tif",
            "mc_img_pap_clock_red_c.tif"
        )
    },
    @{
        # Ademas de las texturas genera los modelos y las animaciones, que no estan en el repo
        # (el piloto deriva del zombi de las Mod Tools). Necesita Blender y tarda unos minutos.
        Name    = "Mini-jefe El Piloto (gen_kart_boss.py)"
        Script  = "tools\blender\gen_kart_boss.py"
        Args    = @()
        Outputs = @(
            "..\..\model_export\$MapName\06_mini_jefe\mc_prop_kart_boss.XMODEL_BIN",
            "..\..\model_export\$MapName\06_mini_jefe\mc_char_kart_pilot.XMODEL_BIN",
            "..\..\xanim_export\$MapName\06_mini_jefe\mc_xa_kart_drive.XANIM_BIN",
            "..\..\xanim_export\$MapName\06_mini_jefe\mc_xa_kart_drive_l.XANIM_BIN",
            "..\..\xanim_export\$MapName\06_mini_jefe\mc_xa_kart_drive_r.XANIM_BIN",
            "..\..\xanim_export\$MapName\06_mini_jefe\mc_xa_kart_death.XANIM_BIN",
            "..\..\xanim_export\$MapName\06_mini_jefe\mc_xa_kart_pilot_drive.XANIM_BIN",
            "..\..\xanim_export\$MapName\06_mini_jefe\mc_xa_kart_pilot_drive_l.XANIM_BIN",
            "..\..\xanim_export\$MapName\06_mini_jefe\mc_xa_kart_pilot_drive_r.XANIM_BIN",
            "..\..\xanim_export\$MapName\06_mini_jefe\mc_xa_kart_pilot_pain.XANIM_BIN",
            "..\..\xanim_export\$MapName\06_mini_jefe\mc_xa_kart_pilot_attack.XANIM_BIN",
            "..\..\xanim_export\$MapName\06_mini_jefe\mc_xa_kart_pilot_eject.XANIM_BIN",
            "..\..\xanim_export\$MapName\06_mini_jefe\mc_xa_kart_pilot_slump.XANIM_BIN",
            "mc_img_kartboss_body_c.tif",
            "mc_img_kartboss_body_n.tif",
            "mc_img_kartboss_body_g.tif",
            "mc_img_kartboss_mech_c.tif",
            "mc_img_kartboss_mech_n.tif",
            "mc_img_kartboss_mech_g.tif",
            "mc_img_kartboss_wheel_c.tif",
            "mc_img_kartboss_wheel_n.tif",
            "mc_img_kartboss_wheel_g.tif",
            "mc_img_kartboss_suit_c.tif",
            "mc_img_kartboss_suit_n.tif",
            "mc_img_kartboss_suit_g.tif",
            "mc_img_kartboss_chest_c.tif",
            "mc_img_kartboss_chest_n.tif",
            "mc_img_kartboss_chest_g.tif",
            "mc_img_kartboss_head_c.tif",
            "mc_img_kartboss_head_n.tif",
            "mc_img_kartboss_head_g.tif",
            "mc_img_kartboss_helmet_c.tif",
            "mc_img_kartboss_helmet_n.tif",
            "mc_img_kartboss_helmet_g.tif",
            "mc_img_kartboss_eyes_c.tif"
        )
    },
    @{
        # Modelos, no texturas: derivan de los coches de las Mod Tools y no estan en el repo.
        Name    = "Coches quemados de la carretera (gen_car_wrecks.py)"
        Script  = "tools\entorno\gen_car_wrecks.py"
        Args    = @()
        Outputs = @(
            "..\..\model_export\$MapName\07_coches_quemados\mc_veh_wreck_sedan.XMODEL_BIN",
            "..\..\model_export\$MapName\07_coches_quemados\mc_veh_wreck_compact.XMODEL_BIN",
            "..\..\model_export\$MapName\07_coches_quemados\mc_veh_wreck_truck.XMODEL_BIN"
        )
    },
    @{
        Name    = "Boxes viejos del Paddock (gen_paddock_tents.py)"
        Script  = "tools\entorno\gen_paddock_tents.py"
        Args    = @("--only-textures")
        Outputs = @(
            "mc_img_box_roof_c.tif",
            "mc_img_box_roof_n.tif",
            "mc_img_box_wall_n_c.tif",
            "mc_img_box_wall_n_n.tif",
            "mc_img_box_wall_s_c.tif",
            "mc_img_box_wall_s_n.tif",
            "mc_img_box_valance_c.tif",
            "mc_img_box_valance_n.tif",
            "mc_img_box_frame_c.tif",
            "mc_img_box_frame_n.tif"
        )
    },
    @{
        Name    = "Arboles y montes del fondo real (gen_vista.py, unos 2-4 minutos)"
        Script  = "tools\entorno\gen_vista.py"
        Args    = @("--only-textures")
        Outputs = @(
            "mc_img_vista_trees_c.tif"
        ) + @(0..32 | ForEach-Object { "mc_img_vista_monte_{0:d2}_c.tif" -f $_; "mc_img_vista_monte_{0:d2}_n.tif" -f $_ })
    },
    @{
        # Necesita Blender (segundos). Los XMODEL_BIN si estan en el repo; aqui solo faltan las texturas.
        Name    = "Castillo de Vimianzo y nacional AC-432 (gen_decorado.py)"
        Script  = "tools\entorno\gen_decorado.py"
        Args    = @()
        Outputs = @(
            "mc_img_castillo_sillar_c.tif",
            "mc_img_castillo_sillar_n.tif",
            "mc_img_castillo_sillar_g.tif",
            "mc_img_castillo_sillar_liquen_c.tif",
            "mc_img_castillo_sillar_negro_c.tif",
            "mc_img_castillo_sillar_musgo_c.tif",
            "mc_img_castillo_mortero_c.tif",
            "mc_img_castillo_mortero_n.tif",
            "mc_img_castillo_mortero_g.tif",
            "mc_img_castillo_tronco_c.tif",
            "mc_img_castillo_tronco_n.tif",
            "mc_img_castillo_tronco_g.tif",
            "mc_img_castillo_hierro_c.tif",
            "mc_img_castillo_hierro_n.tif",
            "mc_img_castillo_hierro_g.tif",
            "mc_img_castillo_carpinteria_c.tif",
            "mc_img_castillo_carpinteria_n.tif",
            "mc_img_castillo_carpinteria_g.tif",
            "mc_img_castillo_palma_c.tif",
            "mc_img_castillo_hueco_c.tif",
            "mc_img_nacional_asfalto_c.tif",
            "mc_img_nacional_pintura_c.tif",
            "mc_img_nacional_bionda_c.tif",
            "mc_img_nacional_arcen_c.tif",
            "mc_img_nacional_negro_c.tif",
            "mc_img_nacional_blanco_c.tif",
            "mc_img_nacional_amarillo_c.tif",
            "mc_img_nacional_acera_c.tif",
            "mc_img_nacional_naranja_c.tif",
            "mc_img_nacional_ambar_c.tif"
        )
    },
    @{
        # Necesita Blender (segundos). Los XMODEL_BIN si estan en el repo; aqui solo faltan las texturas.
        Name    = "Copas Piston (gen_piston_cup.py)"
        Script  = "tools\blender\gen_piston_cup.py"
        Args    = @()
        Outputs = @(
            "mc_img_copa_oro_c.tif",
            "mc_img_copa_oro_s.tif",
            "mc_img_copa_plata_c.tif",
            "mc_img_copa_plata_s.tif",
            "mc_img_copa_bronce_c.tif",
            "mc_img_copa_bronce_s.tif",
            "mc_img_copa_metal_n.tif",
            "mc_img_copa_metal_g.tif",
            "mc_img_copa_peana_c.tif",
            "mc_img_copa_peana_s.tif",
            "mc_img_copa_peana_n.tif",
            "mc_img_copa_peana_g.tif"
        )
    },
    @{
        Name    = "Semaforos y silueta del Easter Egg (gen_eegg_gran_premio.py)"
        Script  = "tools\fase3\gen_eegg_gran_premio.py"
        Args    = @("--only-textures")
        Outputs = @(
            "mc_img_semaforo_red_c.tif",
            "mc_img_semaforo_green_c.tif",
            "mc_img_wallbuy_thundergun_c.tif"
        )
    },
    @{
        Name    = "Siluetas de tiza para armas de pared ICR-1 y MP40 (gen_wallbuy_chalks.py)"
        Script  = "tools\entorno\gen_wallbuy_chalks.py"
        Args    = @("--only-textures")
        Outputs = @(
            "mc_img_wallbuy_icr_c.tif",
            "mc_img_wallbuy_mp40_c.tif"
        )
    },
    @{
        Name    = "Neon azul del cartel exterior del Bar (gen_bar_neon_sign.py)"
        Script  = "tools\bar_interior\gen_bar_neon_sign.py"
        Args    = @("--only-textures")
        Outputs = @(
            "mc_img_bar_neon_blue_c.tif"
        )
    }
)

# Registro de generadores procedurales de sonido .wav (sound_assets\<mapa>\).
# Se regeneran antes de enlazar si falta algun .wav o si el script generador (o sus
# Args) ha cambiado desde la ultima vez: la huella queda en <Name del script>.stamp
# junto a los .wav.
$SoundAssetsDir = Join-Path $ModToolsRoot "sound_assets\$MapName"
# Frases de los personajes: la lista de .wav sale del CSV de alias
$VoxAliasCsv = Join-Path $RepoRoot "sound\aliases\zm_montecalo_vox_aliases.csv"
$VoxOutputs = @(Import-Csv -LiteralPath $VoxAliasCsv | ForEach-Object { $_.FileSpec -replace '^zm_montecalo\\', '' } | Select-Object -Unique)
$SoundGenerators = @(
    @{
        Name    = "Dialogos de los personajes (extract_player_vox.py)"
        Script  = "tools\sonido\extract_player_vox.py"
        Args    = @()
        Outputs = $VoxOutputs
    },
    @{
        Name    = "Motor del mini-jefe kart (gen_kart_engine.py)"
        Script  = "tools\sonido\gen_kart_engine.py"
        Args    = @()
        Outputs = @(
            "mc_kart_engine_loop.wav",
            "mc_kart_engine_start.wav",
            "mc_kart_engine_death.wav"
        )
    },
    @{
        Name    = "Ambiente y mecanicas (gen_ambience.py)"
        Script  = "tools\sonido\gen_ambience.py"
        Args    = @()
        Outputs = @(
            "mc_amb_wind_loop.wav",
            "mc_amb_fire_loop.wav",
            "mc_amb_hum_loop.wav",
            "mc_amb_generator_loop.wav",
            "mc_trap_elec_loop.wav",
            "mc_trap_fire_loop.wav",
            "mc_amb_metal_1.wav",
            "mc_amb_metal_2.wav",
            "mc_amb_thunder_1.wav",
            "mc_amb_thunder_2.wav",
            "mc_tp_link_start.wav",
            "mc_tp_link_done.wav",
            "mc_tp_travel.wav",
            "mc_crystal_break.wav",
            "mc_gate_open.wav",
            "mc_power_on.wav",
            "mc_trap_start.wav",
            "mc_trap_ready.wav",
            "mc_trap_denied.wav",
            "mc_reward.wav",
            "mc_craft_build.wav",
            "mc_nitro.wav",
            "mc_secret_found.wav",
            "mc_radio_static.wav",
            "mc_secret_song.wav"
        )
    },
    @{
        Name    = "Voces provisionales de megafonia (gen_pa_voices.py)"
        Script  = "tools\sonido\gen_pa_voices.py"
        Args    = @()
        Outputs = @(
            "mc_pa_power.wav",
            "mc_pa_teleport.wav",
            "mc_pa_trap.wav",
            "mc_pa_kart.wav",
            "mc_pa_blood_moon.wav"
        )
    },
    @{
        Name    = "Semaforos del Easter Egg (gen_eegg_sounds.py)"
        Script  = "tools\sonido\gen_eegg_sounds.py"
        Args    = @()
        Outputs = @(
            "mc_eegg_light_red.wav",
            "mc_eegg_light_green.wav"
        )
    },
    @{
        Name    = "Chasquido del cartel de meta (gen_cartel_chispa.py)"
        Script  = "tools\sonido\gen_cartel_chispa.py"
        Args    = @()
        Outputs = @("mc_cartel_chispa.wav")
    }
)

function Write-Section {
    param([string]$Title)
    Write-Host ""
    Write-Host "==================================================================" -ForegroundColor Cyan
    Write-Host " $Title" -ForegroundColor Cyan
    Write-Host "==================================================================" -ForegroundColor Cyan
}

function Write-Ok {
    param([string]$Msg)
    Write-Host "[OK]   $Msg" -ForegroundColor Green
}

function Write-Warn {
    param([string]$Msg)
    Write-Host "[WARN] $Msg" -ForegroundColor Yellow
}

function Write-Err {
    param([string]$Msg)
    Write-Host "[FAIL] $Msg" -ForegroundColor Red
}

function Get-NormalizedTextHash {
    param([string]$FilePath)
    $raw = [System.IO.File]::ReadAllText($FilePath)
    $norm = $raw.Replace("`r`n", "`n")
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($norm)
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try {
        $hashBytes = $sha.ComputeHash($bytes)
        return ([System.BitConverter]::ToString($hashBytes) -replace "-", "")
    } finally {
        $sha.Dispose()
    }
}

function Invoke-PythonWithNumpy {
    param(
        [string]$ScriptPath,
        [string[]]$ScriptArgs = @()
    )
    $uvCmd = Get-Command uv -ErrorAction SilentlyContinue
    if ($null -ne $uvCmd) {
        & $uvCmd.Source run --with numpy python $ScriptPath @ScriptArgs | Out-Host
        return $LASTEXITCODE
    }
    $blenderPy = Get-ChildItem "C:\Program Files\Blender Foundation\*\*\python\bin\python.exe" -ErrorAction SilentlyContinue |
        Sort-Object FullName -Descending | Select-Object -First 1
    if ($null -ne $blenderPy) {
        & $blenderPy.FullName $ScriptPath @ScriptArgs | Out-Host
        return $LASTEXITCODE
    }
    $pyCmd = Get-Command python -ErrorAction SilentlyContinue
    if ($null -ne $pyCmd) {
        & $pyCmd.Source $ScriptPath @ScriptArgs | Out-Host
        return $LASTEXITCODE
    }
    throw "No se encontro 'uv', Python de Blender ni 'python' para ejecutar $ScriptPath"
}

function Ensure-GeneratedTextures {
    param([switch]$CheckOnly)
    foreach ($gen in $TextureGenerators) {
        $missing = @()
        foreach ($texFile in $gen.Outputs) {
            $fullTex = Join-Path $TextureAssetsDir $texFile
            if (-not (Test-PathSafe $fullTex)) {
                $missing += $texFile
            }
        }
        if ($missing.Count -eq 0) {
            if ($CheckOnly -or $SkipValidate) {
                Write-Ok "Texturas generadas presentes: $($gen.Name)"
            }
            continue
        }
        if ($CheckOnly) {
            Write-Warn "Faltan texturas de $($gen.Name) en ${TextureAssetsDir}: $($missing -join ', ') (se regeneraran al compilar/enlazar)."
            continue
        }
        Write-Section "Regenerando texturas faltantes: $($gen.Name)"
        Write-Host "Faltan en ${TextureAssetsDir}: $($missing -join ', ')" -ForegroundColor Yellow
        $scriptFull = Join-Path $RepoRoot $gen.Script
        if (-not (Test-PathSafe $scriptFull)) {
            throw "No se encuentra el script generador de texturas: $scriptFull"
        }
        $code = Invoke-PythonWithNumpy -ScriptPath $scriptFull -ScriptArgs $gen.Args
        if ($code -ne 0) {
            throw "El generador de texturas '$($gen.Script)' fallo con codigo $code"
        }
        $stillMissing = @()
        foreach ($texFile in $gen.Outputs) {
            if (-not (Test-PathSafe (Join-Path $TextureAssetsDir $texFile))) {
                $stillMissing += $texFile
            }
        }
        if ($stillMissing.Count -gt 0) {
            throw "Tras ejecutar '$($gen.Script)' siguen faltando texturas: $($stillMissing -join ', ')"
        }
        Write-Ok "Texturas regeneradas correctamente: $($gen.Name)"
    }
}

# ---------------------------------------------------------------------------
# Sonido: precompilar los .sz con cultura invariante antes del Linker
# ---------------------------------------------------------------------------
# snd_convert.exe es .NET y, si Windows usa coma decimal (es-ES), sale con codigo 1
# sin escribir nada. El Linker lo ignora y termina con codigo 2000000 y
# "unable to load file 'sound/zone//<mapa>.all.alias.sz'". Aqui lo lanzamos en un
# powershell.exe aparte con InvariantCulture (punto decimal) para que genere
# usermaps\<mapa>\sound\zone\*.sz; el Linker reutiliza esos archivos aunque su
# propia llamada a snd_convert vuelva a fallar. Verificado en el PC de Alvaro (20-dic-2026).
# Lanza un proceso en la misma consola y lo mata si pasa de TimeoutSec.
# Devuelve su codigo de salida, o $script:TimeoutExitCode si se ha colgado.
$script:TimeoutExitCode = -999
function Invoke-ProcessWithTimeout {
    param(
        [string]$FilePath,
        [string[]]$Arguments,
        [int]$TimeoutSec
    )
    $p = Start-Process -FilePath $FilePath -ArgumentList $Arguments -NoNewWindow -PassThru
    $null = $p.Handle  # sin esto, ExitCode sale vacio con -PassThru
    if (-not $p.WaitForExit($TimeoutSec * 1000)) {
        try { Stop-Process -Id $p.Id -Force -ErrorAction Stop } catch { }
        return $script:TimeoutExitCode
    }
    $p.WaitForExit()
    return $p.ExitCode
}

# Mientras corre el Linker, mata cualquier snd_convert.exe suyo que lleve colgado
# mas de TimeoutSec. Los .sz ya estan precompilados, asi que el Linker sigue sin el.
function Invoke-LinkerWithWatchdog {
    param(
        [string]$Lang,
        [int]$TimeoutSec
    )
    $p = Start-Process -FilePath $LinkerExe -ArgumentList @("-language", $Lang, "-modsource", $MapName) -NoNewWindow -PassThru
    $null = $p.Handle
    while (-not $p.WaitForExit(2000)) {
        foreach ($snd in @(Get-Process -Name "snd_convert" -ErrorAction SilentlyContinue)) {
            try {
                if (((Get-Date) - $snd.StartTime).TotalSeconds -gt $TimeoutSec) {
                    Write-Warn "snd_convert.exe del Linker colgado mas de $TimeoutSec s (PID $($snd.Id)); se cierra y el Linker usa los .sz precompilados."
                    Stop-Process -Id $snd.Id -Force -ErrorAction Stop
                }
            } catch { }
        }
    }
    $p.WaitForExit()
    return $p.ExitCode
}

function Invoke-SoundPrebuild {
    $SndConvertExe = Join-Path $ModToolsRoot "sound\snd_convert.exe"
    $SndZoneDir = Join-Path $RepoRoot "sound\zone"
    if (-not (Test-PathSafe $SndConvertExe)) {
        Write-Warn "No se encuentra snd_convert.exe en $SndConvertExe; el Linker intentara convertir el sonido por su cuenta."
        return
    }
    Write-Section "Precompilando sonido (snd_convert.exe con cultura invariante)"

    # 2a. .wav procedurales: regenerar si faltan o si el generador ha cambiado
    foreach ($gen in $SoundGenerators) {
        $scriptFull = Join-Path $RepoRoot $gen.Script
        if (-not (Test-PathSafe $scriptFull)) {
            throw "No se encuentra el script generador de sonido: $scriptFull"
        }
        $stampPath = Join-Path $SoundAssetsDir ([System.IO.Path]::GetFileNameWithoutExtension($gen.Script) + ".stamp")
        $wantStamp = (Get-NormalizedTextHash $scriptFull) + "|" + ($gen.Args -join " ")
        $haveStamp = ""
        if (Test-PathSafe $stampPath) {
            $haveStamp = ([System.IO.File]::ReadAllText($stampPath)).Trim()
        }
        $missing = @($gen.Outputs | Where-Object { -not (Test-PathSafe (Join-Path $SoundAssetsDir $_)) })
        if ($missing.Count -eq 0 -and $haveStamp -eq $wantStamp) {
            Write-Ok "Sonidos al dia: $($gen.Name)"
            continue
        }
        if ($missing.Count -gt 0) {
            Write-Host "Generando sonidos que faltan ($($gen.Name)): $($missing.Count) ($(($missing | Select-Object -First 5) -join ', ')...)" -ForegroundColor Yellow
        } else {
            Write-Host "El generador ha cambiado desde la ultima vez: regenerando $($gen.Name)" -ForegroundColor Yellow
        }
        $code = Invoke-PythonWithNumpy -ScriptPath $scriptFull -ScriptArgs $gen.Args
        if ($code -ne 0) {
            throw "El generador de sonido '$($gen.Script)' fallo con codigo $code"
        }
        $stillMissing = @($gen.Outputs | Where-Object { -not (Test-PathSafe (Join-Path $SoundAssetsDir $_)) })
        if ($stillMissing.Count -gt 0) {
            throw "Tras ejecutar '$($gen.Script)' siguen faltando: $($stillMissing -join ', ')"
        }
        [System.IO.File]::WriteAllText($stampPath, $wantStamp)
        Write-Ok "Sonidos regenerados: $($gen.Name)"
    }

    # 2b. CSV de alias propios del repo -> share\raw\sound\aliases\ (snd_convert solo lee de ahi)
    $RepoAliasDir = Join-Path $RepoRoot "sound\aliases"
    $Bo3AliasDir = Join-Path $ModToolsRoot "share\raw\sound\aliases"
    if (Test-PathSafe $RepoAliasDir) {
        foreach ($csvFile in (Get-ChildItem -LiteralPath $RepoAliasDir -Filter "*.csv")) {
            Copy-Item -LiteralPath $csvFile.FullName -Destination (Join-Path $Bo3AliasDir $csvFile.Name) -Force
            Write-Ok "Alias copiados: $($csvFile.Name) -> $Bo3AliasDir"
        }
    }
    # 2c. Salas de reverberacion propias -> share\raw\sound\ambients\ (las lee la entrada AMBIENT del .szc)
    $RepoAmbientDir = Join-Path $RepoRoot "sound\ambients"
    $Bo3AmbientDir = Join-Path $ModToolsRoot "share\raw\sound\ambients"
    if (Test-PathSafe $RepoAmbientDir) {
        foreach ($csvFile in (Get-ChildItem -LiteralPath $RepoAmbientDir -Filter "*.csv")) {
            Copy-Item -LiteralPath $csvFile.FullName -Destination (Join-Path $Bo3AmbientDir $csvFile.Name) -Force
            Write-Ok "Ambientes copiados: $($csvFile.Name) -> $Bo3AmbientDir"
        }
    }
    $mapRel = "usermaps\$MapName"
    $passes = @("all") + $Languages
    $rootLit = $ModToolsRoot -replace "'", "''"
    $exeLit = $SndConvertExe -replace "'", "''"
    $sndDirLit = (Split-Path -Parent $SndConvertExe) -replace "'", "''"
    foreach ($pass in $passes) {
        $argList = @("pc", $mapRel, $mapRel, "zone_source", $mapRel, $pass, $MapName)
        $argLiteral = ($argList | ForEach-Object { "'" + ($_ -replace "'", "''") + "'" }) -join ","
        $child = @"
`$ErrorActionPreference = 'Stop'
`$inv = [System.Globalization.CultureInfo]::InvariantCulture
[System.Threading.Thread]::CurrentThread.CurrentCulture = `$inv
[System.Threading.Thread]::CurrentThread.CurrentUICulture = `$inv
[System.Globalization.CultureInfo]::DefaultThreadCurrentCulture = `$inv
[System.Globalization.CultureInfo]::DefaultThreadCurrentUICulture = `$inv
`$env:PATH = '$sndDirLit;' + `$env:PATH
Set-Location -LiteralPath '$rootLit'
[System.Environment]::CurrentDirectory = '$rootLit'
try {
    `$asm = [System.Reflection.Assembly]::LoadFrom('$exeLit')
} catch [System.BadImageFormatException] {
    exit 99
}
`$ep = `$asm.EntryPoint
[string[]]`$a = @($argLiteral)
if (`$ep.GetParameters().Count -eq 0) {
    `$r = `$ep.Invoke(`$null, @())
} else {
    `$r = `$ep.Invoke(`$null, [object[]]@(,`$a))
}
if (`$r -is [int]) { exit `$r }
exit 0
"@
        $enc = [Convert]::ToBase64String([System.Text.Encoding]::Unicode.GetBytes($child))
        $psExe = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"
        # snd_convert a veces lanza un NullReferenceException o se queda colgado
        # (visto por Jano, 21-dic): se corta a los $SndConvertTimeoutSec s y se reintenta.
        $code = -1
        for ($attempt = 1; $attempt -le $SndConvertRetries; $attempt++) {
            $code = Invoke-ProcessWithTimeout -FilePath $psExe -Arguments @("-NoProfile", "-ExecutionPolicy", "Bypass", "-EncodedCommand", $enc) -TimeoutSec $SndConvertTimeoutSec
            if ($code -eq 99) {
                # snd_convert compilado solo para 32 bits: usar el PowerShell de 32 bits
                $psExe = Join-Path $env:SystemRoot "SysWOW64\WindowsPowerShell\v1.0\powershell.exe"
                $code = Invoke-ProcessWithTimeout -FilePath $psExe -Arguments @("-NoProfile", "-ExecutionPolicy", "Bypass", "-EncodedCommand", $enc) -TimeoutSec $SndConvertTimeoutSec
            }
            if ($code -eq 0) { break }
            if ($attempt -lt $SndConvertRetries) {
                if ($code -eq $script:TimeoutExitCode) {
                    Write-Warn "snd_convert.exe ($pass) colgado mas de $SndConvertTimeoutSec s; reintento $($attempt + 1) de $SndConvertRetries."
                } else {
                    Write-Warn "snd_convert.exe ($pass) fallo con codigo $code; reintento $($attempt + 1) de $SndConvertRetries."
                }
                Start-Sleep -Seconds 3
            }
        }
        if ($code -ne 0) {
            throw "snd_convert.exe ($pass) fallo $SndConvertRetries veces (ultimo codigo $code) incluso con cultura invariante. Revisa sound\zoneconfig\$MapName.szc y los CSV de alias."
        }
        Write-Ok "Sonido convertido ($pass)."
    }
    $allSz = Join-Path $SndZoneDir "$MapName.all.alias.sz"
    if (-not (Test-PathSafe $allSz)) {
        throw "snd_convert.exe termino sin generar $allSz"
    }
    Write-Ok "Bancos de sonido listos en $SndZoneDir"
}

# Revisa los .errorlog del Linker: el codigo 2000000 pasa como "aviso" (multiplo de 1000)
# pero puede esconder errores reales como los alias de sonido.
function Test-LinkerErrorLogs {
    param([string]$Lang)
    $logDirs = @(
        (Join-Path $RepoRoot "zone_source\all\assetinfo"),
        (Join-Path $RepoRoot "zone_source\$Lang\assetinfo")
    )
    $soundErrors = @()
    foreach ($dir in $logDirs) {
        if (-not (Test-PathSafe $dir)) { continue }
        foreach ($log in (Get-ChildItem -LiteralPath $dir -Filter "*.errorlog" -ErrorAction SilentlyContinue)) {
            foreach ($line in (Get-Content -LiteralPath $log.FullName)) {
                if ($line -notmatch "ERROR") { continue }
                $clean = $line -replace "\^\d", ""
                if ($clean -match "alias|sound") {
                    $soundErrors += "$($log.Name): $clean"
                } else {
                    Write-Warn "$($log.Name): $clean"
                }
            }
        }
    }
    if ($soundErrors.Count -gt 0) {
        foreach ($e in $soundErrors) { Write-Err $e }
        throw "El Linker ($Lang) no cargo los alias de sonido. Ver errores arriba."
    }
}

# ---------------------------------------------------------------------------
# Validacion estatica de GSC / CSC, GDT y entorno
# ---------------------------------------------------------------------------
function Invoke-ProjectValidation {
    Write-Section "1. Validacion de entorno, GSC/CSC y GDT ($MapName)"
    $ErrorsFound = 0

    # 1.1 Separador decimal de Windows (critico para snd_convert.exe)
    $decSep = [System.Globalization.CultureInfo]::CurrentCulture.NumberFormat.NumberDecimalSeparator
    if ($decSep -ne ".") {
        Write-Warn "Separador decimal de Windows es '$decSep'. -Link precompila el sonido con cultura invariante para evitarlo; si usas el Launcher, cambia el separador a '.' en intl.cpl."
    } else {
        Write-Ok "Separador decimal de Windows: '.'"
    }

    # 1.2 Registro en .zone y chequeo sintactico de scripts/zm/*.gsc y *.csc
    if (-not (Test-Path $ZoneFilePath)) {
        Write-Err "No se encuentra el archivo .zone: $ZoneFilePath"
        $ErrorsFound++
    }
    $zoneText = if (Test-Path $ZoneFilePath) { [System.IO.File]::ReadAllText($ZoneFilePath) } else { "" }

    $scriptFiles = Get-ChildItem -Path $ScriptsDir -File | Where-Object { $_.Extension -in @(".gsc", ".csc") }
    Write-Host "Analizando $($scriptFiles.Count) archivos en scripts/zm/..." -ForegroundColor Gray

    foreach ($file in $scriptFiles) {
        $relZoneEntry = "scriptparsetree,scripts/zm/$($file.Name)"
        if ($zoneText -notmatch [regex]::Escape($relZoneEntry)) {
            Write-Err "$($file.Name) no esta registrado en zone_source/$MapName.zone (falta '$relZoneEntry')."
            $ErrorsFound++
        }

        $lines = [System.IO.File]::ReadAllLines($file.FullName)
        $inBlockComment = $false
        $devBlockDepth = 0

        for ($i = 0; $i -lt $lines.Count; $i++) {
            $lineNo = $i + 1
            $line = $lines[$i]
            $len = $line.Length
            $pos = 0
            $codeOutsideDev = New-Object System.Text.StringBuilder
            $codeAll = New-Object System.Text.StringBuilder
            $inString = $false

            while ($pos -lt $len) {
                $ch = $line[$pos]
                $next = if ($pos + 1 -lt $len) { $line[$pos + 1] } else { [char]0 }

                if ($inBlockComment) {
                    if ($ch -eq '*' -and $next -eq '/') {
                        $inBlockComment = $false
                        $pos += 2
                        continue
                    }
                    $pos++
                    continue
                }

                if ($inString) {
                    if ($ch -eq '\' -and $pos + 1 -lt $len) {
                        $pos += 2
                        continue
                    }
                    if ($ch -eq '"') {
                        $inString = $false
                    }
                    $pos++
                    continue
                }

                # Comentario de linea //
                if ($ch -eq '/' -and $next -eq '/') {
                    break
                }
                # Comentario de bloque /*
                if ($ch -eq '/' -and $next -eq '*') {
                    $inBlockComment = $true
                    $pos += 2
                    continue
                }
                # Inicio devblock /#
                if ($ch -eq '/' -and $next -eq '#') {
                    $devBlockDepth++
                    $pos += 2
                    continue
                }
                # Fin devblock #/
                if ($ch -eq '#' -and $next -eq '/') {
                    if ($devBlockDepth -gt 0) {
                        $devBlockDepth--
                    }
                    $pos += 2
                    continue
                }
                # Cadena "..."
                if ($ch -eq '"') {
                    $inString = $true
                    [void]$codeAll.Append('""')
                    if ($devBlockDepth -eq 0) {
                        [void]$codeOutsideDev.Append('""')
                    }
                    $pos++
                    continue
                }

                [void]$codeAll.Append($ch)
                if ($devBlockDepth -eq 0) {
                    [void]$codeOutsideDev.Append($ch)
                }
                $pos++
            }

            $cleanAll = $codeAll.ToString()
            $cleanOut = $codeOutsideDev.ToString()

            # Regla 1: Prohibido operador ternario (? :)
            if ($cleanAll -match '\?[^?]*:') {
                Write-Err "$($file.Name):$lineNo -> Posible operador ternario (? :) prohibido en GSC/CSC: $($line.Trim())"
                $ErrorsFound++
            }

            # Regla 2: PrintLn(...) fuera de devblock /# ... #/
            if ($cleanOut -match '(?<![A-Za-z0-9_])PrintLn\s*\(') {
                Write-Err "$($file.Name):$lineNo -> Llamada dev-only PrintLn(...) fuera de /# ... #/: $($line.Trim())"
                $ErrorsFound++
            }

            # Regla 3: Earthquake(...) en .csc como funcion global de 5 argumentos
            if ($file.Extension -eq ".csc" -and $cleanAll -match '(?<![A-Za-z0-9_])Earthquake\s*\(([^)]*)\)') {
                $argsText = $Matches[1]
                $argCount = ($argsText -split ',').Count
                if ($argCount -ge 5) {
                    Write-Err "$($file.Name):$lineNo -> Earthquake() en .csc con $argCount parametros (usar metodo de 4 params sobre GetLocalPlayer): $($line.Trim())"
                    $ErrorsFound++
                }
            }
        }

        if ($devBlockDepth -ne 0) {
            Write-Err "$($file.Name) -> Devblock /# ... #/ sin cerrar (profundidad final: $devBlockDepth)."
            $ErrorsFound++
        }
    }

    if ($ErrorsFound -eq 0) {
        Write-Ok "Scripts GSC/CSC y registro en $MapName.zone validados sin errores."
    }

    # 1.3 GDT unico y reglas de valores
    $hasRepoGdt = Test-PathSafe $RepoGdtPath
    $hasBo3Gdt = Test-PathSafe $Bo3GdtPath
    if ($hasRepoGdt -and $hasBo3Gdt) {
        Write-Err "GDT duplicado detectado en ambas rutas:`n       - $RepoGdtPath`n       - $Bo3GdtPath`n       gdtdb.exe fallara con Duplicate asset. Conserva solo el del repo."
        $ErrorsFound++
    } elseif ($hasRepoGdt) {
        Write-Ok "GDT unico activo: $RepoGdtPath"
    } elseif ($hasBo3Gdt) {
        Write-Warn "Solo existe GDT en raiz de BO3 ($Bo3GdtPath), no en el repo."
    }

    $activeGdt = if ($hasRepoGdt) { $RepoGdtPath } elseif ($hasBo3Gdt) { $Bo3GdtPath } else { "" }
    if (-not [string]::IsNullOrWhiteSpace($activeGdt)) {
        $gdtLines = [System.IO.File]::ReadAllLines($activeGdt)
        $gdtErrors = 0
        $gdtText = [System.IO.File]::ReadAllText($activeGdt)
        for ($i = 0; $i -lt $gdtLines.Count; $i++) {
            $ln = $gdtLines[$i]
            if ($ln -match '"BulletCollisionLOD"\s+"LOD0"') {
                Write-Err "GDT linea $($i + 1): BulletCollisionLOD usa 'LOD0' (usar 'High' o 'None')."
                $ErrorsFound++
                $gdtErrors++
            }
        }
        # Comprobar compressionMethod "compressed" solo en bloques diffuseMap (es valido en normalMap/glossMap)
        $imgBlocks = [regex]::Matches($gdtText, '"([^"]+)"\s*\(\s*"image\.gdf"\s*\)\s*\{([^}]*)\}')
        foreach ($blk in $imgBlocks) {
            $assetName = $blk.Groups[1].Value
            $body = $blk.Groups[2].Value
            if ($body -match '"semantic"\s+"diffuseMap"' -and $body -match '"compressionMethod"\s+"compressed"\s*(?:\r?\n|$)') {
                Write-Err "GDT asset '$assetName' (diffuseMap): compressionMethod 'compressed' falla en Linker (usar 'compressed no alpha' o 'compressed high color')."
                $ErrorsFound++
                $gdtErrors++
            }
        }
        if ($gdtErrors -eq 0) {
            Write-Ok "Reglas de GDT verificadas (sin LOD0 ni diffuseMap con compressionMethod 'compressed')."
        }
    }

    # 1.4 Aviso informativo de sincronizacion del .map (solo lectura)
    if ((Test-PathSafe $RepoMapPath) -and (Test-PathSafe $Bo3MapPath)) {
        $hRepo = Get-NormalizedTextHash $RepoMapPath
        $hBo3 = Get-NormalizedTextHash $Bo3MapPath
        if ($hRepo -eq $hBo3) {
            Write-Ok "Copias de $MapName.map sincronizadas (repo == raiz BO3)."
        } else {
            Write-Warn "Las copias de $MapName.map difieren entre repo y raiz BO3 (usa -SyncMap FromBO3 o ToBO3 cuando corresponda)."
        }
    }

    # 1.5 Comprobacion informativa de texturas procedurales (.tif)
    Ensure-GeneratedTextures -CheckOnly

    # 1.6 Validacion de volume_sun (sin solapes, grid_density <= 64, target info_null)
    $SunCheckScript = Join-Path $RepoRoot "tools\fase2\sync_lighting_base.py"
    if ((Test-PathSafe $SunCheckScript) -and (Test-PathSafe $RepoMapPath)) {
        $sunOut = & python $SunCheckScript --check-only --map $RepoMapPath 2>&1
        if ($LASTEXITCODE -ne 0) {
            Write-Err "Validacion de volume_sun fallida:"
            foreach ($ln in $sunOut) { Write-Host "       $ln" }
            $ErrorsFound++
        } else {
            Write-Ok "Volumenes de sol validados (0 solapes, grid_density <= 64, targets info_null OK)."
        }
    }

    return $ErrorsFound
}

# ---------------------------------------------------------------------------
# Sincronizacion explicita del .map (solo si el usuario lo pide)
# ---------------------------------------------------------------------------
if ($SyncMap -eq "FromBO3") {
    Write-Section "Sincronizando $MapName.map (Raiz BO3 -> Repo)"
    if (-not (Test-Path $Bo3MapPath)) {
        throw "No existe la copia de trabajo en raiz BO3: $Bo3MapPath"
    }
    Copy-Item -Path $Bo3MapPath -Destination $RepoMapPath -Force
    Write-Ok "Copiado $Bo3MapPath -> $RepoMapPath"
} elseif ($SyncMap -eq "ToBO3") {
    Write-Section "Sincronizando $MapName.map y model_export (Repo -> Raiz BO3)"
    if (-not (Test-Path $RepoMapPath)) {
        throw "No existe la copia versionada en repo: $RepoMapPath"
    }
    Copy-Item -Path $RepoMapPath -Destination $Bo3MapPath -Force
    Write-Ok "Copiado $RepoMapPath -> $Bo3MapPath"
    # Prefabs propios (ventanas sin temblor de camara): el .map los busca en la raiz de BO3
    $RepoPrefabs = Join-Path $RepoRoot "map_source\_prefabs\$MapName"
    if (Test-PathSafe $RepoPrefabs) {
        $Bo3Prefabs = Join-Path $ModToolsRoot "map_source\_prefabs\$MapName"
        if (-not (Test-PathSafe $Bo3Prefabs)) { New-Item -ItemType Directory -Path $Bo3Prefabs -Force | Out-Null }
        Copy-Item -Path (Join-Path $RepoPrefabs "*") -Destination $Bo3Prefabs -Recurse -Force
        Write-Ok "Sincronizado map_source\_prefabs\$MapName -> $Bo3Prefabs"
    }
    $RepoModels = Join-Path $RepoRoot "model_export\$MapName"
    $Bo3Models = Join-Path $ModToolsRoot "model_export\$MapName"
    if (Test-PathSafe $RepoModels) {
        if (-not (Test-PathSafe $Bo3Models)) { New-Item -ItemType Directory -Path $Bo3Models -Force | Out-Null }
        Copy-Item -Path (Join-Path $RepoModels "*") -Destination $Bo3Models -Recurse -Force
        Write-Ok "Sincronizado model_export\$MapName -> $Bo3Models"
    }
}

# ---------------------------------------------------------------------------
# Ejecutar validaciones
# ---------------------------------------------------------------------------
if (-not $SkipValidate) {
    $errCount = Invoke-ProjectValidation
    if ($errCount -gt 0) {
        Write-Host ""
        Write-Err "Se encontraron $errCount error(es) de validacion. Corrige antes de continuar."
        exit 1
    }
}

if ($ValidateOnly) {
    Write-Host ""
    Write-Ok "Modo -ValidateOnly completado sin errores."
    exit 0
}

# Si no se paso ninguna accion de build/deploy/launch, mostrar ayuda breve
if (-not ($CompileMap -or $UpdateGdt -or $Link -or $Deploy -or $Launch -or $LaunchMenu)) {
    Write-Host ""
    Write-Host "Validacion completada. Para compilar/desplegar, usa por ejemplo:" -ForegroundColor Cyan
    Write-Host "  .\tools\build_and_deploy.ps1 -UpdateGdt -CompileMap -Link -Deploy -Launch" -ForegroundColor White
    exit 0
}

# ---------------------------------------------------------------------------
# Regenerar texturas procedurales .tif faltantes antes de GDTDB / Link
# ---------------------------------------------------------------------------
if ($UpdateGdt -or $CompileMap -or $Link) {
    Ensure-GeneratedTextures
}

# ---------------------------------------------------------------------------
# Actualizar GDTDB (siempre antes de CompileMap para que cod2map vea xmodels nuevos)
# ---------------------------------------------------------------------------
if ($UpdateGdt) {
    Write-Section "2. Actualizando GDTDB (gdtdb.exe /update)"
    if (-not (Test-Path $GdtDbExe)) {
        throw "No se encuentra gdtdb.exe en: $GdtDbExe"
    }
    & $GdtDbExe /update
    if ($LASTEXITCODE -ne 0) {
        throw "gdtdb.exe /update fallo con codigo $LASTEXITCODE"
    }
    Write-Ok "GDTDB actualizado correctamente."
}

# ---------------------------------------------------------------------------
# Compilar BSP + NavMesh con cod2map64.exe (si -CompileMap)
# ---------------------------------------------------------------------------
if ($CompileMap) {
    Write-Section "Compilando BSP + NavMesh (cod2map64.exe)"
    $BinDir = Join-Path $ModToolsRoot "bin"
    $Cod2MapExe = Join-Path $BinDir "cod2map64.exe"
    if (-not (Test-PathSafe $Cod2MapExe)) {
        throw "No se encontro cod2map64.exe en $Cod2MapExe"
    }
    Push-Location $BinDir
    try {
        & $Cod2MapExe -platform pc -navmesh -navvolume -loadFrom "..\map_source\zm\$MapName.map" "..\share\raw\maps\zm\$MapName.d3dbsp"
        if ($LASTEXITCODE -ne 0) {
            throw "cod2map64.exe fallo con codigo $LASTEXITCODE"
        }
    } finally {
        Pop-Location
    }
    Write-Ok "BSP y NavMesh compilados correctamente."
}

# ---------------------------------------------------------------------------
# Enlazar (Link) en los idiomas configurados (por defecto english + spanish)
# ---------------------------------------------------------------------------
if ($Link) {
    Write-Section "3. Enlazando zonas ($($Languages -join ', '))"
    if (-not (Test-Path $LinkerExe)) {
        throw "No se encuentra linker_modtools.exe en: $LinkerExe"
    }
    # Animtrees propios (.atr): se dejan tambien en share\raw\animtrees, donde los guardan los
    # ejemplos de la comunidad, por si el Linker no los busca en la carpeta del usermap.
    $RepoAnimtrees = Join-Path $RepoRoot "animtrees"
    if (Test-PathSafe $RepoAnimtrees) {
        $Bo3Animtrees = Join-Path $ModToolsRoot "share\raw\animtrees"
        New-Item -ItemType Directory -Path $Bo3Animtrees -Force | Out-Null
        Copy-Item -Path (Join-Path $RepoAnimtrees "*.atr") -Destination $Bo3Animtrees -Force
        Write-Ok "Animtrees copiados -> $Bo3Animtrees"
    }
    Invoke-SoundPrebuild
    $MainXpak = Join-Path $SourceZoneDir "$MapName.xpak"
    if (Test-PathSafe $MainXpak) {
        $xpakMB = [math]::Round((Get-Item -LiteralPath $MainXpak).Length / 1MB, 1)
        if ($CleanXpak -or ($MaxXpakMB -gt 0 -and $xpakMB -ge $MaxXpakMB)) {
            $reason = if ($CleanXpak) { "-CleanXpak" } else { "$xpakMB MB >= limite $MaxXpakMB MB" }
            Write-Warn "Eliminando $MapName.xpak ($xpakMB MB; motivo: $reason) para reconstruirlo compacto sin bloques obsoletos."
            Remove-Item -LiteralPath $MainXpak -Force
        }
    }
    foreach ($lang in $Languages) {
        Write-Host "--- Linker ($lang) ---" -ForegroundColor Cyan
        $linkCode = Invoke-LinkerWithWatchdog -Lang $lang -TimeoutSec $SndConvertTimeoutSec
        try {
            Test-LinkerErrorLogs -Lang $lang
        } catch {
            # Fallo transitorio de snd_convert dentro del Linker: un reintento completo
            Write-Warn "$($_.Exception.Message) Reintentando sonido + Linker ($lang) una vez."
            Invoke-SoundPrebuild
            $linkCode = Invoke-LinkerWithWatchdog -Lang $lang -TimeoutSec $SndConvertTimeoutSec
            Test-LinkerErrorLogs -Lang $lang
        }
        if ($linkCode -gt 0 -and ($linkCode % 1000) -eq 0) {
            Write-Warn "linker_modtools.exe ($lang) termino con avisos no fatales (codigo $linkCode, archivos .ff/.xpak generados)."
        } elseif ($linkCode -ne 0) {
            throw "linker_modtools.exe ($lang) fallo con codigo $linkCode"
        }
        Write-Ok "Enlazado completado para idioma '$lang'."
    }
    if (Test-PathSafe $MainXpak) {
        $xpakLen = (Get-Item -LiteralPath $MainXpak).Length
        $xpakMB = [math]::Round($xpakLen / 1MB, 1)
        $xpakGiB = [math]::Round($xpakLen / 1GB, 2)
        if ($xpakMB -ge 3200) {
            Write-Warn "$MapName.xpak pesa $xpakMB MB ($xpakGiB GiB), cerca del limite de 4 GiB. Revisa texturas o ejecuta -CleanXpak."
        } else {
            Write-Ok "$MapName.xpak final: $xpakMB MB ($xpakGiB GiB)."
        }
    }
}

# ---------------------------------------------------------------------------
# Desplegar carpeta zone\ al juego real (Call of Duty Black Ops III\)
# ---------------------------------------------------------------------------
if ($Deploy) {
    Write-Section "4. Desplegando zone\ al juego real"
    if (-not (Test-Path $SourceZoneDir)) {
        throw "No existe la carpeta de salida zone\: $SourceZoneDir (ejecuta -Link primero)."
    }

    $srcNorm = (Resolve-Path $SourceZoneDir).Path.TrimEnd('\')
    if (-not (Test-Path $TargetZoneDir)) {
        New-Item -ItemType Directory -Path $TargetZoneDir -Force | Out-Null
    }
    $dstNorm = (Resolve-Path $TargetZoneDir).Path.TrimEnd('\')

    if ($srcNorm -ieq $dstNorm) {
        Write-Ok "Mod Tools y el juego comparten la misma carpeta; no hace falta copiar zone\."
    } else {
        Copy-Item -Path (Join-Path $SourceZoneDir "*") -Destination $TargetZoneDir -Recurse -Force
        Write-Ok "Archivos copiados a: $TargetZoneDir"
    }
}

# ---------------------------------------------------------------------------
# Lanzar BlackOps3.exe con el mapa cargado (+devmap) o en el menu principal
# ---------------------------------------------------------------------------
if ($Launch -and $LaunchMenu) {
    throw "No combines -Launch y -LaunchMenu a la vez; elige uno de los dos."
}

if ($Launch) {
    Write-Section "5. Lanzando BlackOps3.exe (+devmap $MapName)"
    if (-not (Test-Path $GameExe)) {
        throw "No se encuentra BlackOps3.exe en: $GameExe (usa -GameRoot para indicar la ruta)."
    }
    Start-Process -FilePath $GameExe -ArgumentList "+set", "fs_game", $MapName, "+devmap", $MapName -WorkingDirectory $GameRoot
    Write-Ok "BlackOps3.exe lanzado desde $GameRoot"
} elseif ($LaunchMenu) {
    Write-Section "5. Lanzando BlackOps3.exe (menu principal, sin +devmap)"
    if (-not (Test-Path $GameExe)) {
        throw "No se encuentra BlackOps3.exe en: $GameExe (usa -GameRoot para indicar la ruta)."
    }
    Start-Process -FilePath $GameExe -WorkingDirectory $GameRoot
    Write-Ok "BlackOps3.exe lanzado en menu principal desde $GameRoot (Zombies -> Cambiar mapa -> MONTECALO)"
}
