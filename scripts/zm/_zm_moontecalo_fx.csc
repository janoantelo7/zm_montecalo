#using scripts\codescripts\struct;
#using scripts\shared\clientfield_shared;
#using scripts\shared\exploder_shared;
#using scripts\shared\system_shared;
#using scripts\shared\util_shared;

#insert scripts\shared\shared.gsh;
#insert scripts\shared\version.gsh;

#namespace zm_moontecalo_fx;

//*****************************************************************************
// FX (lado cliente) - Luna de Sangre, relampagos y feedback audiovisual
//
// No usa assets FX nuevos: todo se dispara con EXPLODERS colocados en Radiant
// (ver RADIANT_CHECKLIST.md, seccion 9). Si un exploder no existe, la llamada
// simplemente no hace nada.
//*****************************************************************************

// Bancos de niebla (bitmask). El banco 2 debe definirse en la niebla del mapa.
#define MOONTECALO_FOG_BANK_NORMAL     1
#define MOONTECALO_FOG_BANK_BLOOD_MOON 2

#define MOONTECALO_EXP_LIGHTNING       "fx_moontecalo_lightning"
#define MOONTECALO_EXP_TRAP            "fx_moontecalo_trap_active"
#define MOONTECALO_EXP_EXFIL           "fx_moontecalo_exfil_flares"
#define MOONTECALO_EXP_CRYSTAL_PREFIX  "fx_moontecalo_crystal_break_"

function autoexec __init__sytem__()
{
	system::register( "zm_moontecalo_fx", &__init__, &__main__, undefined );
}

function __init__()
{
	// Mismo orden y bits que _zm_moontecalo_fx.gsc
	clientfield::register( "world", "moontecalo_blood_moon",  VERSION_SHIP, 1, "int", &cb_blood_moon,  false, false );
	clientfield::register( "world", "moontecalo_crystal_hit", VERSION_SHIP, 6, "int", &cb_crystal_hit, false, false );
	clientfield::register( "world", "moontecalo_trap_active", VERSION_SHIP, 1, "int", &cb_trap_active, false, false );
	clientfield::register( "world", "moontecalo_exfil_state", VERSION_SHIP, 2, "int", &cb_exfil_state, false, false );

	level.moontecalo_blood_moon_cl = false;
}

function __main__()
{
	level thread lightning_think();
}

//*****************************************************************************
// LUNA DE SANGRE
//*****************************************************************************

function cb_blood_moon( n_local_client, n_old, n_new, b_new_ent, b_initial_snap, str_field, b_was_timejump )
{
	if ( n_new == 1 )
	{
		level.moontecalo_blood_moon_cl = true;
		SetWorldFogActiveBank( n_local_client, MOONTECALO_FOG_BANK_BLOOD_MOON );
	}
	else
	{
		level.moontecalo_blood_moon_cl = false;
		SetWorldFogActiveBank( n_local_client, MOONTECALO_FOG_BANK_NORMAL );
	}
}

// Relampagos: raros en rondas normales, frecuentes durante la Luna de Sangre.
function private lightning_think()
{
	while ( true )
	{
		if ( level.moontecalo_blood_moon_cl )
		{
			wait( RandomFloatRange( 3.0, 8.0 ) );
		}
		else
		{
			wait( RandomFloatRange( 18.0, 40.0 ) );
		}

		exploder::stop_exploder( MOONTECALO_EXP_LIGHTNING );
		wait( 0.05 );
		exploder::exploder( MOONTECALO_EXP_LIGHTNING );
	}
}

//*****************************************************************************
// CRISTALES DE ETER OSCURO
//*****************************************************************************

function cb_crystal_hit( n_local_client, n_old, n_new, b_new_ent, b_initial_snap, str_field, b_was_timejump )
{
	if ( n_new < 1 || b_initial_snap )
	{
		return;
	}

	str_exploder = MOONTECALO_EXP_CRYSTAL_PREFIX + n_new;
	exploder::stop_exploder( str_exploder );
	exploder::exploder( str_exploder );

	shake_local( n_local_client, 0.25, 0.6 );
}

//*****************************************************************************
// TRAMPA ELECTRICA
//*****************************************************************************

function cb_trap_active( n_local_client, n_old, n_new, b_new_ent, b_initial_snap, str_field, b_was_timejump )
{
	if ( n_new == 1 )
	{
		exploder::exploder( MOONTECALO_EXP_TRAP );
		shake_local( n_local_client, 0.15, 1.0 );
	}
	else
	{
		exploder::stop_exploder( MOONTECALO_EXP_TRAP );
	}
}

//*****************************************************************************
// EXTRACCION EN HELICOPTERO
//*****************************************************************************

function cb_exfil_state( n_local_client, n_old, n_new, b_new_ent, b_initial_snap, str_field, b_was_timejump )
{
	if ( n_new == 1 )
	{
		exploder::exploder( MOONTECALO_EXP_EXFIL );
	}
	else if ( n_new == 2 )
	{
		shake_local( n_local_client, 0.4, 3.0 );
	}
	else
	{
		exploder::stop_exploder( MOONTECALO_EXP_EXFIL );
	}
}

//*****************************************************************************
// UTILIDADES
//*****************************************************************************

function private shake_local( n_local_client, n_scale, n_duration )
{
	e_player = GetLocalPlayer( n_local_client );
	if ( isdefined( e_player ) )
	{
		Earthquake( n_local_client, n_scale, n_duration, e_player.origin, 128 );
	}
}
