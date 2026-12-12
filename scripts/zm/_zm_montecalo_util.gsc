#using scripts\shared\flag_shared;
#using scripts\shared\hud_util_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_score;
#using scripts\zm\_zm_utility;

#insert scripts\shared\shared.gsh;

#namespace zm_montecalo_util;

//*****************************************************************************
// UTIL - Helpers compartidos por los modulos de Montecalo
//
// No tiene init(): solo funciones publicas sin estado. Los modulos nuevos
// (craftables, torreta, nitro, secretos) las usan para no duplicar logica.
//*****************************************************************************

// Log en consola con prefijo de modulo, p.ej. log( "[Craft] ", "texto" ).
function log( str_prefix, str_msg )
{
	/# PrintLn( str_prefix + str_msg ); #/
}

// Crea un flag de nivel si aun no existe.
function init_flag( str_flag )
{
	if ( !level flag::exists( str_flag ) )
	{
		level flag::init( str_flag );
	}
}

// Cobra n_cost al jugador si es valido y tiene puntos. Devuelve true si pago.
function try_buy( e_player, n_cost )
{
	if ( !isdefined( e_player ) || !zm_utility::is_player_valid( e_player ) )
	{
		return false;
	}

	if ( e_player.score < n_cost )
	{
		e_player PlaySound( "zmb_no_cha_ching" );
		return false;
	}

	e_player zm_score::minus_to_player_score( n_cost );
	e_player PlaySound( "zmb_cha_ching" );
	return true;
}

// Suma puntos a todos los jugadores validos.
function give_team_points( n_points )
{
	foreach ( e_player in GetPlayers() )
	{
		if ( zm_utility::is_player_valid( e_player ) )
		{
			e_player zm_score::add_to_player_score( n_points );
		}
	}
}

// Reproduce un alias en una entidad; si str_alias es "" o undefined no hace nada.
// Asi un alias custom que aun no existe se puede dejar vacio sin romper nada.
function play_sound_safe( e_ent, str_alias )
{
	if ( !isdefined( e_ent ) || !isdefined( str_alias ) || str_alias == "" )
	{
		return;
	}

	e_ent PlaySound( str_alias );
}

// trigger_use esferico creado por script (para piezas, etc.).
function spawn_use_trigger( v_origin, n_radius, n_height, str_hint )
{
	e_trig = Spawn( "trigger_radius_use", v_origin, 0, n_radius, n_height );
	e_trig SetCursorHint( "HINT_NOICON" );
	e_trig TriggerIgnoreTeam();
	e_trig SetVisibleToAll();
	if ( isdefined( str_hint ) )
	{
		e_trig SetHintString( str_hint );
	}
	return e_trig;
}

// Texto de servidor centrado arriba (mismo estilo que el contador de la extraccion).
function create_server_hud( n_y, n_scale )
{
	hud_text = hud::createServerFontString( "objective", n_scale );
	hud_text.horzAlign = "center";
	hud_text.vertAlign = "top";
	hud_text.alignX = "center";
	hud_text.alignY = "top";
	hud_text.y = n_y;
	hud_text.alpha = 1;
	hud_text.foreground = true;
	hud_text.hidewheninmenu = true;
	return hud_text;
}
