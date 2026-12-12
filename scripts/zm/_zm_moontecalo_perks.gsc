#using scripts\shared\array_shared;
#using scripts\shared\flag_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_zonemgr;

#insert scripts\shared\shared.gsh;

#namespace zm_moontecalo_perks;

//*****************************************************************************
// PERKS - Reparto de perks por zona segun el GDD
//
// Las maquinas de perks de BO3 NO se crean por script: se colocan en Radiant
// (prefabs del template). Lo que hace este modulo es:
//   1. Guardar en level.moontecalo_perk_zones que perk va en que zona, para que
//      otros modulos (Easter Egg, HUD...) puedan consultarlo.
//   2. Comprobar al empezar la partida que cada maquina colocada en Radiant
//      esta dentro de la zona correcta y avisar en pantalla si falta alguna,
//      si sobra alguna que no esta en el GDD o si esta en otra zona.
//
// Tabla del GDD (seccion 3 y 4):
//   Quick Revive  -> start_zone           (Zona 1, spawn)
//   Juggernog     -> curva_sur_zone       (Zona 2, muro de neumaticos)
//   Speed Cola    -> recta_meta_zone      (Zona 3, contenedor central)
//   Stamin-Up     -> recta_meta_zone      (SUPOSICION: el GDD no le da zona)
//   Double Tap 2  -> paddock_central_zone (SUPOSICION: el GDD no le da zona)
//
// Para cambiar el reparto basta con editar register_gdd_perks().
// Uso: llamar a zm_moontecalo_perks::init() DESPUES de zm_usermap::main().
//*****************************************************************************

// 1 = muestra avisos en pantalla al empezar la partida. Poner 0 al publicar.
#define MOONTECALO_PERK_CHECK 1

function init()
{
	register_gdd_perks();

	if ( MOONTECALO_PERK_CHECK )
	{
		level thread check_perk_machines();
	}
}

//*****************************************************************************
// TABLA DEL GDD
//*****************************************************************************

function private register_gdd_perks()
{
	level.moontecalo_perk_zones = [];
	level.moontecalo_perk_names = [];

	add_gdd_perk( "specialty_quickrevive", "Quick Revive",  "start_zone" );
	add_gdd_perk( "specialty_armorvest",   "Juggernog",     "curva_sur_zone" );
	add_gdd_perk( "specialty_fastreload",  "Speed Cola",    "recta_meta_zone" );
	add_gdd_perk( "specialty_staminup",    "Stamin-Up",     "recta_meta_zone" );
	add_gdd_perk( "specialty_doubletap2",  "Double Tap 2",  "paddock_central_zone" );
}

function private add_gdd_perk( str_perk, str_name, str_zone )
{
	level.moontecalo_perk_zones[ str_perk ] = str_zone;
	level.moontecalo_perk_names[ str_perk ] = str_name;
}

// Devuelve la zona del GDD para una perk (p.ej. "specialty_armorvest"),
// o undefined si la perk no esta en el GDD.
function get_gdd_zone_for_perk( str_perk )
{
	if ( !isdefined( level.moontecalo_perk_zones ) )
	{
		return undefined;
	}
	return level.moontecalo_perk_zones[ str_perk ];
}

//*****************************************************************************
// COMPROBACION DE MAQUINAS COLOCADAS EN RADIANT
//*****************************************************************************

function private check_perk_machines()
{
	level flag::wait_till( "initial_blackscreen_passed" );

	if ( level flag::exists( "zones_initialized" ) )
	{
		level flag::wait_till( "zones_initialized" );
	}

	// Cada maquina de perk del template tiene un trigger con
	// targetname "zombie_vending" y script_noteworthy = nombre de la perk.
	a_triggers = GetEntArray( "zombie_vending", "targetname" );

	a_found = [];
	n_problems = 0;

	foreach ( e_trig in a_triggers )
	{
		str_perk = e_trig.script_noteworthy;
		if ( !isdefined( str_perk ) )
		{
			continue;
		}

		a_found[ str_perk ] = true;

		str_expected = get_gdd_zone_for_perk( str_perk );
		if ( !isdefined( str_expected ) )
		{
			IPrintLn( "^3[Perks] Sobra " + str_perk + ": no esta en el GDD. Borra su maquina en Radiant." );
			n_problems++;
			continue;
		}

		str_actual = zm_zonemgr::get_zone_from_position( e_trig.origin + ( 0, 0, 32 ), true );
		str_name = level.moontecalo_perk_names[ str_perk ];

		if ( !isdefined( str_actual ) )
		{
			IPrintLn( "^3[Perks] " + str_name + " esta fuera de cualquier zona. Debe ir en " + str_expected + "." );
			n_problems++;
		}
		else if ( str_actual != str_expected )
		{
			IPrintLn( "^3[Perks] " + str_name + " esta en " + str_actual + ", el GDD dice " + str_expected + "." );
			n_problems++;
		}
	}

	foreach ( str_perk in GetArrayKeys( level.moontecalo_perk_zones ) )
	{
		if ( !isdefined( a_found[ str_perk ] ) )
		{
			IPrintLn( "^3[Perks] Falta " + level.moontecalo_perk_names[ str_perk ] + " (va en " + level.moontecalo_perk_zones[ str_perk ] + ")." );
			n_problems++;
		}
	}

	if ( n_problems == 0 )
	{
		IPrintLn( "^2[Perks] Las 5 perks del GDD estan en su zona." );
	}
}
