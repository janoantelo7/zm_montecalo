#using scripts\shared\array_shared;
#using scripts\shared\flag_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_zonemgr;
#using scripts\zm\zm_usermap;

#insert scripts\shared\shared.gsh;

// FX de maquina encendida de The Giant: los usa zm_usermap::perk_init(), que no los
// precarga. Vienen en zm_levelcommon, no hace falta anadirlos a la zone.
#precache( "fx", "zombie/fx_perk_quick_revive_factory_zmb" );
#precache( "fx", "zombie/fx_perk_juggernaut_factory_zmb" );
#precache( "fx", "zombie/fx_perk_sleight_of_hand_factory_zmb" );
#precache( "fx", "zombie/fx_perk_stamin_up_factory_zmb" );
#precache( "fx", "zombie/fx_perk_doubletap2_factory_zmb" );
#precache( "fx", "zombie/fx_perk_mule_kick_factory_zmb" );
#precache( "fx", "zombie/fx_perk_daiquiri_factory_zmb" );

#namespace zm_montecalo_perks;

//*****************************************************************************
// PERKS - Reparto de perks por zona segun el GDD
//
// Las maquinas de perks de BO3 NO se crean por script: se colocan en Radiant
// (prefabs del template). Lo que hace este modulo es:
//   1. Guardar en level.montecalo_perk_zones que perk va en que zona, para que
//      otros modulos (Easter Egg, HUD...) puedan consultarlo.
//   2. Comprobar al empezar la partida que cada maquina colocada en Radiant
//      esta dentro de la zona correcta y avisar en pantalla si falta alguna,
//      si sobra alguna que no esta en el GDD o si esta en otra zona.
//   3. Hacer que las maquinas se iluminen al dar la corriente. Treyarch lanza el
//      FX de cada maquina 3 s despues de encenderla (zm_perks::perk_fx), pero
//      zm_usermap.gsc nunca llama a perk_init(), que es quien elige los FX de
//      The Giant. Tiene que ir DESPUES de zm_usermap::main(), porque
//      zm_perks::init() escribe antes los FX genericos. En solitario, Quick
//      Revive ya arranca encendida, como en todos los mapas de Treyarch.
//   4. Quitar el limite de 4 perks por jugador (zm_perks::init() lo pone a 4): se
//      pueden llevar todas a la vez (decision de Alvaro 2026-12-31).
//
// Tabla del GDD (seccion 3 y 4):
//   Quick Revive  -> start_zone           (Zona 1, spawn)
//   Juggernog     -> curva_sur_zone       (Zona 2, muro de neumaticos)
//   Speed Cola    -> recta_meta_zone      (Zona 3, contenedor central)
//   Stamin-Up     -> recta_meta_zone      (confirmado por Alvaro 2026-12-16)
//   Double Tap 2  -> paddock_central_zone (confirmado por Alvaro 2026-12-16)
//   Mule Kick     -> curva_sur_zone       (pedida por Alvaro 2026-12-31)
//   Deadshot, Widow's Wine y Electric Cherry no tienen maquina: solo salen en la
//   Wunderfizz (_zm_montecalo_wunderfizz.gsc).
//
// Para cambiar el reparto basta con editar register_gdd_perks().
// Uso: llamar a zm_montecalo_perks::init() DESPUES de zm_usermap::main().
//*****************************************************************************

// 1 = muestra avisos en pantalla al empezar la partida (solo para depurar)
#define montecalo_PERK_CHECK 0

function init()
{
	register_gdd_perks();

	// Sin limite: tantas como perks haya cargadas (ver punto 4 de la cabecera)
	level.perk_purchase_limit = level._custom_perks.size;

	// FX de luz de las maquinas (ver punto 3 de la cabecera)
	zm_usermap::perk_init();

	if ( montecalo_PERK_CHECK )
	{
		level thread check_perk_machines();
	}
}

//*****************************************************************************
// TABLA DEL GDD
//*****************************************************************************

function private register_gdd_perks()
{
	level.montecalo_perk_zones = [];
	level.montecalo_perk_names = [];

	add_gdd_perk( "specialty_quickrevive", "Quick Revive",  "start_zone" );
	add_gdd_perk( "specialty_armorvest",   "Juggernog",     "curva_sur_zone" );
	add_gdd_perk( "specialty_fastreload",  "Speed Cola",    "recta_meta_zone" );
	add_gdd_perk( "specialty_staminup",    "Stamin-Up",     "recta_meta_zone" );
	add_gdd_perk( "specialty_doubletap2",  "Double Tap 2",  "paddock_central_zone" );
	add_gdd_perk( "specialty_additionalprimaryweapon", "Mule Kick", "curva_sur_zone" );
}

function private add_gdd_perk( str_perk, str_name, str_zone )
{
	level.montecalo_perk_zones[ str_perk ] = str_zone;
	level.montecalo_perk_names[ str_perk ] = str_name;
}

// Devuelve la zona del GDD para una perk (p.ej. "specialty_armorvest"),
// o undefined si la perk no esta en el GDD.
function get_gdd_zone_for_perk( str_perk )
{
	if ( !isdefined( level.montecalo_perk_zones ) )
	{
		return undefined;
	}
	return level.montecalo_perk_zones[ str_perk ];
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
		str_name = level.montecalo_perk_names[ str_perk ];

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

	foreach ( str_perk in GetArrayKeys( level.montecalo_perk_zones ) )
	{
		if ( !isdefined( a_found[ str_perk ] ) )
		{
			IPrintLn( "^3[Perks] Falta " + level.montecalo_perk_names[ str_perk ] + " (va en " + level.montecalo_perk_zones[ str_perk ] + ")." );
			n_problems++;
		}
	}

	if ( n_problems == 0 )
	{
		IPrintLn( "^2[Perks] Las " + level.montecalo_perk_zones.size + " perks del GDD estan en su zona." );
	}
}
