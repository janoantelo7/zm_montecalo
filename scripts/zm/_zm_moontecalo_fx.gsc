#using scripts\shared\clientfield_shared;
#using scripts\shared\system_shared;

#insert scripts\shared\shared.gsh;
#insert scripts\shared\version.gsh;

#namespace zm_moontecalo_fx;

//*****************************************************************************
// FX (lado servidor) - Registro de clientfields y puente hacia _zm_moontecalo_fx.csc
//
// IMPORTANTE: el orden y los bits de los clientfields de este archivo deben
// coincidir EXACTAMENTE con los de _zm_moontecalo_fx.csc.
//
//   world  moontecalo_blood_moon   1 bit  -> 1 durante la Luna de Sangre
//   world  moontecalo_crystal_hit  6 bits -> id del cristal roto (1..63)
//   world  moontecalo_trap_active  1 bit  -> 1 mientras la trampa esta activa
//   world  moontecalo_exfil_state  2 bits -> 0 reposo, 1 aguante, 2 exito
//*****************************************************************************

function autoexec __init__sytem__()
{
	system::register( "zm_moontecalo_fx", &__init__, undefined, undefined );
}

function __init__()
{
	clientfield::register( "world", "moontecalo_blood_moon",  VERSION_SHIP, 1, "int" );
	clientfield::register( "world", "moontecalo_crystal_hit", VERSION_SHIP, 6, "int" );
	clientfield::register( "world", "moontecalo_trap_active", VERSION_SHIP, 1, "int" );
	clientfield::register( "world", "moontecalo_exfil_state", VERSION_SHIP, 2, "int" );

	level thread watch_blood_moon();
}

function private watch_blood_moon()
{
	while ( true )
	{
		level waittill( "moontecalo_blood_moon_start" );
		level clientfield::set( "moontecalo_blood_moon", 1 );

		level waittill( "moontecalo_blood_moon_end" );
		level clientfield::set( "moontecalo_blood_moon", 0 );
	}
}

// n_id: 1..63. Valores fuera de rango se ignoran. Llamar con "thread" (espera 0.1 s).
function crystal_break( n_id )
{
	if ( n_id < 1 || n_id > 63 )
	{
		return;
	}

	// Si dos cristales se rompen en el mismo frame con el mismo id, el cliente no
	// ve el cambio; reseteamos primero a 0 para forzar el callback.
	level clientfield::set( "moontecalo_crystal_hit", 0 );
	wait( 0.1 );
	level clientfield::set( "moontecalo_crystal_hit", n_id );
}

function trap_state( b_active )
{
	if ( b_active )
	{
		level clientfield::set( "moontecalo_trap_active", 1 );
	}
	else
	{
		level clientfield::set( "moontecalo_trap_active", 0 );
	}
}

// 0 = reposo, 1 = aguante en curso, 2 = extraccion con exito
function exfil_state( n_state )
{
	level clientfield::set( "moontecalo_exfil_state", n_state );
}
