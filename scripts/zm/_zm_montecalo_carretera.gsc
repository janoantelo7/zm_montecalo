#using scripts\codescripts\struct;
#using scripts\shared\flag_shared;
#using scripts\shared\laststand_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_utility;

#insert scripts\shared\shared.gsh;

// FX del helicoptero estrellado. Los nombres deben
// coincidir con el texto que hay tras "fx (siempre): " en el
// script_noteworthy de los montecalo_fx_marker que coloca tools/fase3/gen_fase3_3.py.
// Todos existen en share\raw\fx (comprobado en la Fase 3.3).
#precache( "fx", "fire/fx_fire_vehicle_sector" );
#precache( "fx", "smoke/fx_smk_plume_4000_slow_black" );
#precache( "fx", "fire/fx_fire_ground_rubble_50x50" );
#precache( "fx", "smoke/fx_smk_vehicle_sector" );

#namespace zm_montecalo_carretera;

#define CARRETERA_MARKER_TN        "montecalo_fx_marker"

#define CARRETERA_BURN_RADIUS      48     // radio de quemadura alrededor de un fuego de suelo (u.)
#define CARRETERA_BURN_HEIGHT      64     // diferencia maxima de altura jugador/fuego para quemar
#define CARRETERA_BURN_DAMAGE      10     // dano por tick (Juggernog aguanta 25 ticks)
#define CARRETERA_BURN_INTERVAL    0.5    // segundos entre ticks

//*****************************************************************************
// ZONA 5 - Carretera Nacional y Helicoptero Estrellado (carretera_heli_zone)
//
// La zona, la puerta 6, los spawners y el helicoptero ya estan en el .map y en
// _zm_montecalo_zones.gsc. Este modulo anade lo que
// faltaba para que la zona "viva" sin tener que colocar FX a mano en Radiant:
//
//   1. FX automaticos: lee los script_struct montecalo_fx_marker y
//      - "fx (siempre): <fx>"            -> el FX arranca al cargar el mapa y no para
//                                            (fuego y humo denso del estrellado).
//   2. Fuego que quema: los fuegos de suelo ("fire/..." a la altura del jugador)
//      hacen CARRETERA_BURN_DAMAGE cada CARRETERA_BURN_INTERVAL s a quien se meta
//      dentro de CARRETERA_BURN_RADIUS. No afecta a caidos.
//
//*****************************************************************************

function init()
{
	level.montecalo_carretera_burn_fires = [];

	level thread setup_marker_fx();
}

//*****************************************************************************
// 1. FX AUTOMATICOS
//*****************************************************************************

function private setup_marker_fx()
{
	// Esperar a que los jugadores esten conectados para que el FX se replique
	level flag::wait_till( "initial_blackscreen_passed" );
	util::wait_network_frame();

	a_markers = struct::get_array( CARRETERA_MARKER_TN, "targetname" );
	if ( !isdefined( a_markers ) || a_markers.size == 0 )
	{
		/#
		PrintLn( "zm_montecalo_carretera: no hay montecalo_fx_marker en el mapa" );
		#/
		return;
	}

	foreach ( s_marker in a_markers )
	{
		if ( !isdefined( s_marker.script_noteworthy ) )
		{
			continue;
		}

		str_fx = marker_fx_name( s_marker.script_noteworthy );
		if ( str_fx == "" )
		{
			continue;
		}

		if ( starts_with( s_marker.script_noteworthy, "fx " ) )
		{
			e_anchor = spawn_fx_anchor( s_marker.origin, str_fx );

			// Fuego de suelo: tambien quema
			if ( isdefined( e_anchor ) && starts_with( str_fx, "fire/" ) )
			{
				ARRAY_ADD( level.montecalo_carretera_burn_fires, s_marker.origin );
			}
		}
	}

	if ( level.montecalo_carretera_burn_fires.size > 0 )
	{
		level thread burn_think();
	}

}

// "fx (siempre): fire/fx_x" -> "fire/fx_x". Devuelve "" si no hay ": ".
function private marker_fx_name( str_note )
{
	a_parts = StrTok( str_note, ":" );
	if ( a_parts.size < 2 )
	{
		return "";
	}

	str_fx = a_parts[ a_parts.size - 1 ];
	// quitar espacios iniciales
	while ( str_fx.size > 0 && GetSubStr( str_fx, 0, 1 ) == " " )
	{
		str_fx = GetSubStr( str_fx, 1 );
	}
	return str_fx;
}

function private starts_with( str, str_prefix )
{
	if ( str.size < str_prefix.size )
	{
		return false;
	}
	return GetSubStr( str, 0, str_prefix.size ) == str_prefix;
}

function private spawn_fx_anchor( v_origin, str_fx )
{
	e_anchor = Spawn( "script_model", v_origin );
	if ( !isdefined( e_anchor ) )
	{
		return undefined;
	}
	e_anchor SetModel( "tag_origin" );
	PlayFXOnTag( str_fx, e_anchor, "tag_origin" );
	return e_anchor;
}

//*****************************************************************************
// 2. FUEGO QUE QUEMA
//*****************************************************************************

function private burn_think()
{
	n_radius_sq = CARRETERA_BURN_RADIUS * CARRETERA_BURN_RADIUS;

	while ( true )
	{
		wait( CARRETERA_BURN_INTERVAL );

		foreach ( e_player in GetPlayers() )
		{
			if ( !zm_utility::is_player_valid( e_player ) )
			{
				continue;
			}

			foreach ( v_fire in level.montecalo_carretera_burn_fires )
			{
				if ( Abs( e_player.origin[2] - v_fire[2] ) > CARRETERA_BURN_HEIGHT )
				{
					continue;
				}
				if ( Distance2DSquared( e_player.origin, v_fire ) > n_radius_sq )
				{
					continue;
				}

				e_player DoDamage( CARRETERA_BURN_DAMAGE, v_fire );
				break;
			}
		}
	}
}
