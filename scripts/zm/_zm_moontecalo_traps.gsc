#using scripts\shared\flag_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_score;
#using scripts\zm\_zm_utility;
#using scripts\zm\_zm_moontecalo_fx;

#insert scripts\shared\shared.gsh;

#namespace zm_moontecalo_traps;

#define TRAP_COST 1000
#define TRAP_ACTIVE_TIME 25
#define TRAP_COOLDOWN_TIME 45

//*****************************************************************************
// TRAPS - Trampa electrica comprable en la chicane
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
		return;
	}

	foreach ( e_trig in a_triggers )
	{
		e_trig SetCursorHint( "HINT_NOICON" );
		e_trig SetHintString( &"ZOMBIE_NEED_POWER" );
	}

	level flag::wait_till( "power_on" );

	level.moontecalo_chicane_trap_busy = false;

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

		if ( IS_TRUE( level.moontecalo_chicane_trap_busy ) )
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

		level.moontecalo_chicane_trap_busy = true;
		e_player zm_score::minus_to_player_score( TRAP_COST );
		e_player PlaySound( "zmb_cha_ching" );

		set_trap_triggers_hint( a_triggers, "Barrera electrica activa..." );
		run_electric_trap( e_damage_trig, e_player );

		set_trap_triggers_hint( a_triggers, "Barrera electrica en enfriamiento..." );
		wait( TRAP_COOLDOWN_TIME );

		level.moontecalo_chicane_trap_busy = false;
		set_trap_triggers_hint( a_triggers, "Pulsa ^3&&1^7 para activar la Barrera Electrica [Coste: " + TRAP_COST + "]" );
	}
}

function private run_electric_trap( e_damage_trig, e_owner )
{
	n_end_time = GetTime() + ( TRAP_ACTIVE_TIME * 1000 );
	zm_moontecalo_fx::trap_state( true );

	while ( GetTime() < n_end_time )
	{
		a_zombies = GetAISpeciesArray( "axis", "all" );
		foreach ( e_zombie in a_zombies )
		{
			if ( IsAlive( e_zombie ) && e_zombie IsTouching( e_damage_trig ) )
			{
				e_zombie DoDamage( e_zombie.health + 666, e_zombie.origin, e_owner, undefined, "none", "MOD_ELECTROCUTED" );
			}
		}

		wait( 0.25 );
	}

	zm_moontecalo_fx::trap_state( false );
}

function private set_trap_triggers_hint( a_triggers, str_hint )
{
	foreach ( e_trig in a_triggers )
	{
		e_trig SetHintString( str_hint );
	}
}
