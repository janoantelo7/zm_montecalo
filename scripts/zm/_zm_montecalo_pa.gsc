#using scripts\codescripts\struct;
#using scripts\shared\flag_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_montecalo_util;

#insert scripts\shared\shared.gsh;

#namespace zm_montecalo_pa;

#define PA_SPEAKER_TN      "mc_pa_speaker"
#define PA_MESSAGE_TIME    8.5    // segundos reservados por aviso (evita que se pisen)
#define PA_QUEUE_MAX       3      // si hay mas en cola, los avisos nuevos se descartan

//*****************************************************************************
// PA - Megafonia del kartodromo
//
// Radiant: script_struct "mc_pa_speaker" (uno por altavoz, los coloca
// tools/entorno/place_giant_f5.py). Cada aviso suena a la vez en todos.
// Voces provisionales: tools/sonido/gen_pa_voices.py (alias mc_pa_*).
//
// Otros modulos pueden usar zm_montecalo_pa::announce( "mc_pa_..." ).
//*****************************************************************************

function init()
{
	level.montecalo_pa_queue = [];
	level.montecalo_pa_speakers = struct::get_array( PA_SPEAKER_TN, "targetname" );
	if ( !isdefined( level.montecalo_pa_speakers ) || level.montecalo_pa_speakers.size == 0 )
	{
		zm_montecalo_util::log( "[PA] ", "Sin altavoces mc_pa_speaker: megafonia desactivada" );
		return;
	}

	level thread pa_main();
	level thread watch_power();
	level thread announce_on( "montecalo_tp_linked",        "mc_pa_teleport" );
	level thread announce_on( "montecalo_trap_on",          "mc_pa_trap" );
	level thread announce_on( "montecalo_kart_boss_spawned", "mc_pa_kart" );
	level thread announce_on( "montecalo_blood_moon_start", "mc_pa_blood_moon" );
	level thread watch_exfil();
}

function announce( str_alias )
{
	if ( !isdefined( level.montecalo_pa_queue ) || level.montecalo_pa_queue.size >= PA_QUEUE_MAX )
	{
		return;
	}
	level.montecalo_pa_queue[ level.montecalo_pa_queue.size ] = str_alias;
}

function private pa_main()
{
	level endon( "end_game" );

	while ( true )
	{
		if ( level.montecalo_pa_queue.size == 0 )
		{
			wait( 0.25 );
			continue;
		}

		str_alias = level.montecalo_pa_queue[ 0 ];
		ArrayRemoveIndex( level.montecalo_pa_queue, 0 );

		foreach ( s_speaker in level.montecalo_pa_speakers )
		{
			PlaySoundAtPosition( str_alias, s_speaker.origin );
		}
		wait( PA_MESSAGE_TIME );
	}
}

function private watch_power()
{
	level flag::wait_till( "power_on" );
	wait( 2.5 );
	announce( "mc_pa_power" );
}

function private announce_on( str_notify, str_alias )
{
	level endon( "end_game" );

	while ( true )
	{
		level waittill( str_notify );
		announce( str_alias );
	}
}

function private watch_exfil()
{
	while ( true )
	{
		level waittill( "montecalo_exfil_state", n_state );
		if ( n_state == 1 )
		{
			announce( "mc_pa_exfil" );
		}
		else if ( n_state == 3 )
		{
			announce( "mc_pa_heli" );
		}
	}
}
