#using scripts\codescripts\struct;
#using scripts\shared\clientfield_shared;
#using scripts\shared\flag_shared;
#using scripts\shared\system_shared;
#using scripts\shared\util_shared;

#insert scripts\shared\shared.gsh;
#insert scripts\shared\version.gsh;

#precache( "fx", "smoke/fx_smk_line_25_black" );
#precache( "fx", "fire/fx_fire_barrel_30x30" );
#precache( "fx", "fire/fx_fire_barrel_embers_30x30" );
#precache( "fx", "electric/fx_elec_sparks_burst_sm_physx_wind" );

#namespace zm_montecalo_fx;

//*****************************************************************************
// FX (lado servidor) - Registro de clientfields y puente hacia _zm_montecalo_fx.csc
//
// IMPORTANTE: el orden y los bits de los clientfields de este archivo deben
// coincidir EXACTAMENTE con los de _zm_montecalo_fx.csc.
//
//   world  montecalo_blood_moon   1 bit  -> 1 durante la Luna de Sangre
//   world  montecalo_crystal_hit  6 bits -> id del cristal roto (1..63)
//   world  montecalo_trap_active  1 bit  -> 1 mientras la trampa esta activa
//   world  montecalo_exfil_state  2 bits -> 0 reposo, 1 aguante, 2 exito, 3 helicoptero posado
//   world  montecalo_power        1 bit  -> 1 con la electricidad activa (zumbido de farolas...)
//
// Los FX de ambiente (karts, niebla, polvo, bidones...) los lanza el cliente
// (_zm_montecalo_fx.csc) a partir de los script_struct del mapa: ya no gastan
// una entidad de servidor cada uno.
//*****************************************************************************

function autoexec __init__sytem__()
{
	system::register( "zm_montecalo_fx", &__init__, &__main__, undefined );
}

function __init__()
{
	clientfield::register( "world", "montecalo_blood_moon",  VERSION_SHIP, 1, "int" );
	clientfield::register( "world", "montecalo_crystal_hit", VERSION_SHIP, 6, "int" );
	clientfield::register( "world", "montecalo_trap_active", VERSION_SHIP, 1, "int" );
	clientfield::register( "world", "montecalo_exfil_state", VERSION_SHIP, 2, "int" );
	clientfield::register( "world", "montecalo_power", VERSION_SHIP, 1, "int" );

	// El mini-jefe del kart los lleva en el tubo de escape: siguen en el servidor
	level._effect[ "kart_engine_smoke" ]  = "smoke/fx_smk_line_25_black";
	level._effect[ "kart_engine_fire" ]   = "fire/fx_fire_barrel_30x30";
	level._effect[ "kart_engine_embers" ] = "fire/fx_fire_barrel_embers_30x30";
	level._effect[ "elec_sparks_wind" ]   = "electric/fx_elec_sparks_burst_sm_physx_wind"; // Easter Egg (_zm_montecalo_eegg.gsc)

	level thread watch_blood_moon();
}

function __main__()
{
	level thread watch_power();
}

function private watch_power()
{
	while ( !level flag::exists( "power_on" ) )
	{
		wait( 0.05 );
	}
	level flag::wait_till( "power_on" );
	level clientfield::set( "montecalo_power", 1 );
}

function private watch_blood_moon()
{
	while ( true )
	{
		level waittill( "montecalo_blood_moon_start" );
		level clientfield::set( "montecalo_blood_moon", 1 );

		level waittill( "montecalo_blood_moon_end" );
		level clientfield::set( "montecalo_blood_moon", 0 );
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
	level clientfield::set( "montecalo_crystal_hit", 0 );
	wait( 0.1 );
	level clientfield::set( "montecalo_crystal_hit", n_id );
}

function trap_state( b_active )
{
	if ( b_active )
	{
		level clientfield::set( "montecalo_trap_active", 1 );
	}
	else
	{
		level clientfield::set( "montecalo_trap_active", 0 );
	}
}

// 0 = reposo, 1 = aguante en curso, 2 = extraccion con exito, 3 = helicoptero de rescate posado
function exfil_state( n_state )
{
	level clientfield::set( "montecalo_exfil_state", n_state );

	// FX de servidor de la Zona 5 (_zm_montecalo_carretera.gsc): bengalas y polvo del rotor
	level notify( "montecalo_exfil_state", n_state );
}
