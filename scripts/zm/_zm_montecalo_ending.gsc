#using scripts\shared\flag_shared;
#using scripts\shared\hud_util_shared;
#using scripts\shared\laststand_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_score;
#using scripts\zm\_zm_utility;
#using scripts\zm\_zm_montecalo_fx;
#using scripts\zm\_zm_montecalo_hud;

#insert scripts\shared\shared.gsh;

#namespace zm_montecalo_ending;

#define EXFIL_COST              25000
#define EXFIL_HOLDOUT_TIME      90     // segundos de aguante hasta que llega el helicoptero
#define EXFIL_BOARDING_TIME     15     // segundos con el helicoptero aterrizado (revivir a caidos)
#define EXFIL_FALLBACK_RADIUS   700    // si no hay trigger heli_exfil_zone, radio alrededor de heli_exfil_trigger
#define EXFIL_RETRY_DELAY       20     // espera antes de poder reintentar tras un fallo

//*****************************************************************************
// ENDING - Extraccion comprable en el helicoptero estrellado (Zona 5)
//
// Flujo:
//   1. Con power_on, un jugador paga EXFIL_COST en heli_exfil_trigger.
//   2. AGUANTE (EXFIL_HOLDOUT_TIME s): contador en pantalla; los zombis siguen
//      spawneando (zona carretera_heli_zone activa). Se avisa si alguien cae.
//   3. EMBARQUE (EXFIL_BOARDING_TIME s): el helicoptero aterriza; los caidos
//      dentro del area pueden ser revividos.
//   4. EXITO si al final hay >= 1 jugador vivo (no caido) dentro del area:
//      flag "exfil_success" y fin de partida. Los caidos/ausentes se quedan.
//      FALLO si no queda nadie extraible: se reabre el trigger tras un retraso
//      (el coste no se devuelve). Si todos mueren, el juego termina por si solo.
//*****************************************************************************

function init()
{
	if ( !level flag::exists( "exfil_started" ) )
	{
		level flag::init( "exfil_started" );
	}
	if ( !level flag::exists( "exfil_success" ) )
	{
		level flag::init( "exfil_success" );
	}

	level thread setup_exfil_ending();
}

//*****************************************************************************
// API publica (la usa _zm_montecalo_eegg.gsc para reutilizar el area)
//*****************************************************************************

// true si existe heli_exfil_trigger en el mapa (necesario para definir el area).
function has_exfil_area()
{
	e_trig = GetEnt( "heli_exfil_trigger", "targetname" );
	return isdefined( e_trig );
}

// true si el jugador esta dentro del area de extraccion (heli_exfil_zone o,
// si no existe, radio EXFIL_FALLBACK_RADIUS alrededor de heli_exfil_trigger).
function is_player_in_exfil_area( e_player )
{
	e_trig = GetEnt( "heli_exfil_trigger", "targetname" );
	if ( !isdefined( e_trig ) )
	{
		return false;
	}

	e_area = GetEnt( "heli_exfil_zone", "targetname" );
	return is_in_area( e_player, e_trig, e_area );
}

function private setup_exfil_ending()
{
	level flag::wait_till( "initial_blackscreen_passed" );

	e_trig = GetEnt( "heli_exfil_trigger", "targetname" );
	if ( !isdefined( e_trig ) )
	{
		return;
	}

	e_area = GetEnt( "heli_exfil_zone", "targetname" );

	e_trig SetCursorHint( "HINT_NOICON" );
	e_trig SetHintString( &"ZOMBIE_NEED_POWER" );

	level flag::wait_till( "power_on" );

	while ( true )
	{
		e_trig SetHintString( "Pulsa ^3&&1^7 para Extraccion en Helicoptero [Coste: " + EXFIL_COST + "]" );

		e_player = wait_for_purchase( e_trig );

		e_trig TriggerEnable( false );
		e_trig SetHintString( "" );

		level flag::set( "exfil_started" );
		b_success = run_extraction( e_trig, e_area, e_player );
		level flag::clear( "exfil_started" );

		if ( b_success )
		{
			level flag::set( "exfil_success" );
			zm_montecalo_fx::exfil_state( 2 );
			IPrintLnBold( "Extraccion completada! Has escapado de Montecalo." );
			wait( 3.0 );
			level notify( "end_game" );
			return;
		}

		zm_montecalo_fx::exfil_state( 0 );
		IPrintLnBold( "La extraccion ha fallado: nadie llego al helicoptero. Reintento disponible en " + EXFIL_RETRY_DELAY + "s" );
		wait( EXFIL_RETRY_DELAY );
		e_trig TriggerEnable( true );
	}
}

function private wait_for_purchase( e_trig )
{
	while ( true )
	{
		e_trig waittill( "trigger", e_player );

		if ( !zm_utility::is_player_valid( e_player ) )
		{
			continue;
		}

		if ( e_player.score < EXFIL_COST )
		{
			e_player PlaySound( "zmb_no_cha_ching" );
			continue;
		}

		e_player zm_score::minus_to_player_score( EXFIL_COST );
		e_player PlaySound( "zmb_cha_ching" );
		return e_player;
	}
}

// Devuelve true si la extraccion tiene exito.
function private run_extraction( e_trig, e_area, e_buyer )
{
	zm_montecalo_fx::exfil_state( 1 );
	IPrintLnBold( "Extraccion solicitada! Resiste " + EXFIL_HOLDOUT_TIME + " segundos cerca del helicoptero." );

	level thread watch_downed_players( e_trig, e_area );

	b_use_hud = IS_TRUE( level.montecalo_hud_enabled );
	hud_timer = undefined;
	if ( b_use_hud )
	{
		zm_montecalo_hud::start_exfil_countdown( "EXTRACCION EN CURSO - VE A LA CARRETERA", EXFIL_HOLDOUT_TIME, false );
	}
	else
	{
		hud_timer = create_timer_hud();
	}

	n_remaining = EXFIL_HOLDOUT_TIME;

	while ( n_remaining > 0 )
	{
		if ( !b_use_hud && isdefined( hud_timer ) )
		{
			hud_timer SetText( "Extraccion: " + n_remaining + "s" );
		}

		if ( n_remaining == 60 || n_remaining == 30 || n_remaining == 10 )
		{
			IPrintLnBold( "Extraccion en " + n_remaining + " segundos. Mantente en la Zona 5!" );
		}

		wait( 1.0 );
		n_remaining--;
	}

	IPrintLnBold( "El helicoptero ha aterrizado! Sube a bordo y revive a los caidos!" );

	if ( b_use_hud )
	{
		zm_montecalo_hud::start_exfil_countdown( "HELICOPTERO ATERRIZADO - EMBARQUE", EXFIL_BOARDING_TIME, true );
	}

	n_boarding = EXFIL_BOARDING_TIME;
	while ( n_boarding > 0 )
	{
		if ( !b_use_hud && isdefined( hud_timer ) )
		{
			hud_timer SetText( "Embarque: " + n_boarding + "s" );
		}
		wait( 1.0 );
		n_boarding--;
	}

	if ( b_use_hud )
	{
		zm_montecalo_hud::stop_exfil_countdown();
	}
	else if ( isdefined( hud_timer ) )
	{
		hud_timer Destroy();
	}
	level notify( "montecalo_exfil_holdout_done" );

	return resolve_extraction( e_trig, e_area );
}

// Cuenta quien esta extraible y avisa a los que se quedan.
function private resolve_extraction( e_trig, e_area )
{
	n_saved = 0;

	foreach ( e_player in GetPlayers() )
	{
		if ( !is_extractable( e_player, e_trig, e_area ) )
		{
			IPrintLnBold( e_player.playername + " se queda atras..." );
			continue;
		}

		n_saved++;
	}

	return ( n_saved > 0 );
}

function private is_extractable( e_player, e_trig, e_area )
{
	if ( !zm_utility::is_player_valid( e_player ) )
	{
		return false;
	}

	if ( e_player laststand::player_is_in_laststand() )
	{
		return false;
	}

	return is_in_area( e_player, e_trig, e_area );
}

function private is_in_area( e_player, e_trig, e_area )
{
	if ( isdefined( e_area ) )
	{
		return e_player IsTouching( e_area );
	}

	return ( Distance2D( e_player.origin, e_trig.origin ) <= EXFIL_FALLBACK_RADIUS );
}

// Avisa una vez cuando un jugador cae durante la extraccion.
function private watch_downed_players( e_trig, e_area )
{
	level endon( "montecalo_exfil_holdout_done" );
	level endon( "end_game" );

	while ( true )
	{
		foreach ( e_player in GetPlayers() )
		{
			b_down = e_player laststand::player_is_in_laststand();

			if ( b_down && !IS_TRUE( e_player.montecalo_exfil_down_notified ) )
			{
				e_player.montecalo_exfil_down_notified = true;
				IPrintLnBold( e_player.playername + " ha caido! Revivelo antes de que parta el helicoptero" );
			}
			else if ( !b_down )
			{
				e_player.montecalo_exfil_down_notified = false;
			}
		}

		wait( 0.5 );
	}
}

function private create_timer_hud()
{
	hud_timer = hud::createServerFontString( "objective", 1.6 );
	hud_timer.horzAlign = "center";
	hud_timer.vertAlign = "top";
	hud_timer.alignX = "center";
	hud_timer.alignY = "top";
	hud_timer.y = 70;
	hud_timer.alpha = 1;
	hud_timer.foreground = true;
	hud_timer.hidewheninmenu = true;
	return hud_timer;
}
