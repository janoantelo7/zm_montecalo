#using scripts\shared\flag_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_score;
#using scripts\zm\_zm_utility;

#insert scripts\shared\shared.gsh;

#namespace zm_moontecalo_ending;

#define EXFIL_COST 25000

//*****************************************************************************
// ENDING - Extraccion comprable en el helicoptero estrellado
//*****************************************************************************

function init()
{
	level thread setup_exfil_ending();
}

function private setup_exfil_ending()
{
	level flag::wait_till( "initial_blackscreen_passed" );

	e_trig = GetEnt( "heli_exfil_trigger", "targetname" );
	if ( !isdefined( e_trig ) )
	{
		return;
	}

	e_trig SetCursorHint( "HINT_NOICON" );
	e_trig SetHintString( &"ZOMBIE_NEED_POWER" );

	level flag::wait_till( "power_on" );

	e_trig SetHintString( "Pulsa ^3&&1^7 para Extraccion en Helicoptero [Coste: " + EXFIL_COST + "]" );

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

		e_trig TriggerEnable( false );
		e_trig SetHintString( "" );

		IPrintLnBold( "Extraccion solicitada! Evacuando circuito de Montecalo..." );
		wait( 3.0 );

		level notify( "end_game" );
		break;
	}
}
