#using scripts\shared\flag_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_score;
#using scripts\zm\_zm_utility;
#using scripts\zm\_zm_montecalo_fx;

#insert scripts\shared\shared.gsh;

#namespace zm_montecalo_traps;

#define TRAP_COST 1000
#define TRAP_ACTIVE_TIME 25
#define TRAP_COOLDOWN_TIME 45
#define TRAP_TICK 0.25              // cada cuanto se comprueba quien toca el volumen
#define TRAP_PLAYER_DAMAGE 15       // dano a jugadores dentro (nunca los tumba), 0 = desactivado
#define TRAP_PLAYER_DAMAGE_EVERY 1000   // ms entre descargas al mismo jugador

//*****************************************************************************
// TRAPS - Trampa electrica comprable en la chicane
//
// Radiant (lo coloca tools/fase3/gen_fase3_2.py, ver RADIANT_CHECKLIST.md sec. 4):
//   trigger_use      "chicane_trap_trigger"  uno o varios paneles de compra
//   trigger_multiple "chicane_trap_damage"   el pasillo de la chicane
//   script_model     "chicane_trap_arc"      (opcional) arcos que parpadean
//
// Mata a los zombis que tocan el volumen durante TRAP_ACTIVE_TIME s. Como las
// trampas de Treyarch, la baja no da puntos ni cuenta para los Desafios (el
// atacante es el propio volumen). A los jugadores solo les da calambrazos que
// nunca los tumban.
// Notifies: "montecalo_chicane_trap_on", "montecalo_chicane_trap_off".
//*****************************************************************************

function init()
{
	level thread setup_chicane_trap();
}

function private setup_chicane_trap()
{
	level flag::wait_till( "initial_blackscreen_passed" );

	a_triggers = GetEntArray( "chicane_trap_trigger", "targetname" );
	e_damage_trig = GetEnt( "chicane_trap_damage", "targetname" );

	if ( !isdefined( a_triggers ) || a_triggers.size == 0 || !isdefined( e_damage_trig ) )
	{
		/# PrintLn( "[Traps] Falta chicane_trap_trigger o chicane_trap_damage en Radiant: trampa desactivada" ); #/
		return;
	}

	level.montecalo_chicane_trap_arcs = GetEntArray( "chicane_trap_arc", "targetname" );
	foreach ( e_arc in level.montecalo_chicane_trap_arcs )
	{
		e_arc Hide();
	}

	foreach ( e_trig in a_triggers )
	{
		e_trig SetCursorHint( "HINT_NOICON" );
		e_trig SetHintString( &"ZOMBIE_NEED_POWER" );
	}

	level flag::wait_till( "power_on" );

	level.montecalo_chicane_trap_busy = false;

	foreach ( e_trig in a_triggers )
	{
		e_trig thread chicane_trap_trigger_think( a_triggers, e_damage_trig );
	}
}

function private chicane_trap_trigger_think( a_triggers, e_damage_trig )
{
	self SetHintString( "Pulsa ^3&&1^7 para activar la Barrera Electrica [Coste: " + TRAP_COST + "]" );

	while ( true )
	{
		self waittill( "trigger", e_player );

		if ( IS_TRUE( level.montecalo_chicane_trap_busy ) )
		{
			continue;
		}

		if ( !zm_utility::is_player_valid( e_player ) )
		{
			continue;
		}

		if ( e_player.score < TRAP_COST )
		{
			e_player PlaySound( "zmb_no_cha_ching" );
			continue;
		}

		level.montecalo_chicane_trap_busy = true;
		e_player zm_score::minus_to_player_score( TRAP_COST );
		e_player PlaySound( "zmb_cha_ching" );

		set_trap_triggers_hint( a_triggers, "Barrera electrica activa..." );
		run_electric_trap( e_damage_trig, e_player );

		set_trap_triggers_hint( a_triggers, "Barrera electrica en enfriamiento..." );
		wait( TRAP_COOLDOWN_TIME );

		level.montecalo_chicane_trap_busy = false;
		set_trap_triggers_hint( a_triggers, "Pulsa ^3&&1^7 para activar la Barrera Electrica [Coste: " + TRAP_COST + "]" );
	}
}

function private run_electric_trap( e_damage_trig, e_owner )
{
	n_end_time = GetTime() + ( TRAP_ACTIVE_TIME * 1000 );
	zm_montecalo_fx::trap_state( true );
	level notify( "montecalo_chicane_trap_on", e_owner );
	level thread flicker_arcs();

	while ( GetTime() < n_end_time )
	{
		a_zombies = GetAISpeciesArray( "axis", "all" );
		foreach ( e_zombie in a_zombies )
		{
			if ( IsAlive( e_zombie ) && e_zombie IsTouching( e_damage_trig ) )
			{
				// Atacante = el volumen (como zm_traps): sin puntos ni baja de Desafio
				e_zombie DoDamage( e_zombie.health + 666, e_zombie.origin, e_damage_trig, e_damage_trig, "none", "MOD_ELECTROCUTED" );
			}
		}

		shock_players( e_damage_trig );

		wait( TRAP_TICK );
	}

	level notify( "montecalo_chicane_trap_off" );
	zm_montecalo_fx::trap_state( false );
}

// Calambrazo a los jugadores dentro del volumen. Nunca baja la vida por debajo de 1.
function private shock_players( e_damage_trig )
{
	if ( TRAP_PLAYER_DAMAGE <= 0 )
	{
		return;
	}

	n_now = GetTime();
	foreach ( e_player in GetPlayers() )
	{
		if ( !zm_utility::is_player_valid( e_player ) || !e_player IsTouching( e_damage_trig ) )
		{
			continue;
		}

		if ( isdefined( e_player.montecalo_trap_next_shock ) && n_now < e_player.montecalo_trap_next_shock )
		{
			continue;
		}

		e_player.montecalo_trap_next_shock = n_now + TRAP_PLAYER_DAMAGE_EVERY;

		if ( e_player.health > TRAP_PLAYER_DAMAGE + 1 )
		{
			e_player DoDamage( TRAP_PLAYER_DAMAGE, e_player.origin );
		}
		e_player PlayRumbleOnEntity( "damage_heavy" );
	}
}

// Los arcos se encienden y apagan al azar mientras dure la trampa.
function private flicker_arcs()
{
	level endon( "montecalo_chicane_trap_off" );

	a_arcs = level.montecalo_chicane_trap_arcs;
	if ( !isdefined( a_arcs ) || a_arcs.size == 0 )
	{
		return;
	}

	level thread hide_arcs_on_off( a_arcs );

	while ( true )
	{
		foreach ( e_arc in a_arcs )
		{
			if ( RandomInt( 100 ) < 60 )
			{
				e_arc Show();
			}
			else
			{
				e_arc Hide();
			}
		}

		wait( RandomFloatRange( 0.05, 0.2 ) );
	}
}

function private hide_arcs_on_off( a_arcs )
{
	level waittill( "montecalo_chicane_trap_off" );

	foreach ( e_arc in a_arcs )
	{
		if ( isdefined( e_arc ) )
		{
			e_arc Hide();
		}
	}
}

function private set_trap_triggers_hint( a_triggers, str_hint )
{
	foreach ( e_trig in a_triggers )
	{
		e_trig SetHintString( str_hint );
	}
}
