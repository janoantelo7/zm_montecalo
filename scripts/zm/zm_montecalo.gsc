#using scripts\codescripts\struct;

#using scripts\shared\array_shared;
#using scripts\shared\callbacks_shared;
#using scripts\shared\clientfield_shared;
#using scripts\shared\compass;
#using scripts\shared\exploder_shared;
#using scripts\shared\flag_shared;
#using scripts\shared\laststand_shared;
#using scripts\shared\math_shared;
#using scripts\shared\scene_shared;
#using scripts\shared\util_shared;

#insert scripts\shared\shared.gsh;
#insert scripts\shared\version.gsh;

#insert scripts\zm\_zm_utility.gsh;

#using scripts\zm\_load;
#using scripts\zm\_zm;
#using scripts\zm\_zm_audio;
#using scripts\zm\_zm_powerups;
#using scripts\zm\_zm_utility;
#using scripts\zm\_zm_weapons;
#using scripts\zm\_zm_zonemgr;

#using scripts\shared\ai\zombie_utility;

//Perks: seis con maquina propia (Juggernog, Speed Cola, Quick Revive, Double Tap 2, Stamin-Up, Mule Kick)
// y tres que solo salen en la Wunderfizz (Deadshot, Widow's Wine, Electric Cherry).
// La lista tiene que ser la misma en zm_montecalo.gsc y zm_montecalo.csc.
#using scripts\zm\_zm_pack_a_punch;
#using scripts\zm\_zm_pack_a_punch_util;
#using scripts\zm\_zm_perk_additionalprimaryweapon;
#using scripts\zm\_zm_perk_deadshot;
#using scripts\zm\_zm_perk_doubletap2;
#using scripts\zm\_zm_perk_electric_cherry;
#using scripts\zm\_zm_perk_juggernaut;
#using scripts\zm\_zm_perk_quick_revive;
#using scripts\zm\_zm_perk_sleight_of_hand;
#using scripts\zm\_zm_perk_staminup;
#using scripts\zm\_zm_perk_widows_wine;

//Powerups
#using scripts\zm\_zm_powerup_double_points;
#using scripts\zm\_zm_powerup_carpenter;
#using scripts\zm\_zm_powerup_fire_sale;
#using scripts\zm\_zm_powerup_free_perk;
#using scripts\zm\_zm_powerup_full_ammo;
#using scripts\zm\_zm_powerup_insta_kill;
#using scripts\zm\_zm_powerup_nuke;
//#using scripts\zm\_zm_powerup_weapon_minigun;

//Traps
#using scripts\zm\_zm_trap_electric;

#using scripts\zm\zm_usermap;

// Modulos custom de Montecalo
#using scripts\zm\_zm_montecalo_fx;
#using scripts\zm\_zm_montecalo_cleanup;
#using scripts\zm\_zm_montecalo_pa;
#using scripts\zm\_zm_montecalo_zones;
#using scripts\zm\_zm_montecalo_crystals;
#using scripts\zm\_zm_montecalo_power;
#using scripts\zm\_zm_montecalo_teleporter;
#using scripts\zm\_zm_montecalo_traps;
#using scripts\zm\_zm_montecalo_rounds;
#using scripts\zm\_zm_montecalo_kart_boss;
#using scripts\zm\_zm_montecalo_perks;
#using scripts\zm\_zm_montecalo_wunderfizz;
#using scripts\zm\_zm_montecalo_trials;
#using scripts\zm\_zm_montecalo_secrets;
#using scripts\zm\_zm_montecalo_hud;
#using scripts\zm\_zm_montecalo_marcador;
#using scripts\zm\_zm_montecalo_eegg_reward;
#using scripts\zm\_zm_montecalo_eegg;
#using scripts\zm\_zm_montecalo_castillo;
#using scripts\zm\_zm_montecalo_wallbuys;

//*****************************************************************************
// MAIN
//*****************************************************************************

function main()
{
	// Pre-inicializacion antes de zm_usermap::main()
	level._zombie_custom_add_weapons = &custom_add_weapons;

	zm_usermap::main();

	// Frases de los personajes (matar, recargar sin municion, perks, caja...): zm_usermap no las carga
	level thread load_player_vox();

	// Al volver a mejorar un arma en el Pack-a-Punch se cambia de accesorio (como en The Giant)
	zm_pap_util::enable_swap_attachments();

	// Configuracion de Zonas del circuito (despues de zm_usermap::main())
	level.zones = [];
	level.zone_manager_init_func = &zm_montecalo_zones::zone_init;
	init_zones[0] = "start_zone";
	level thread zm_zonemgr::manage_zones( init_zones );

	level.pathdist_type = PATHDIST_ORIGINAL;

	// Inicializacion de modulos gameplay de Montecalo
	zm_montecalo_rounds::init();
	zm_montecalo_cleanup::init();      // Recicla los zombis rezagados
	zm_montecalo_kart_boss::init();    // Mini-jefe "El Piloto" (zombi en kart), tras rounds
	zm_montecalo_crystals::init();
	zm_montecalo_power::init();
	zm_montecalo_teleporter::init();
	zm_montecalo_traps::init();
	zm_montecalo_perks::init();
	zm_montecalo_wunderfizz::init();   // Bebida al azar, tras perks
	zm_montecalo_trials::init();

	// Secretos de exploracion (cancion secreta + radios de lore)
	zm_montecalo_secrets::init();

	// HUD del circuito (zona actual, electricidad/PaP, Luna de Sangre y desafios)
	zm_montecalo_hud::init();

	// Cartel de meta: pantalla con ronda y estadisticas, y foco que falla
	zm_montecalo_marcador::init();

	// Megafonia: despues de los modulos cuyos avisos anuncia
	zm_montecalo_pa::init();

	// Recompensa del Easter Egg: registra el gancho antes de lanzar el Easter Egg
	zm_montecalo_eegg_reward::init();

	// Easter Egg: despues de los modulos que usa (Desafios, trampa, rondas y El Piloto)
	zm_montecalo_eegg::init();

	// Patio del castillo: jugadores a salvo de los zombis y Thundergun a la venta
	zm_montecalo_castillo::init();

	// Armas de pared: ICR-1 y zona de compra del resto
	zm_montecalo_wallbuys::init();
}

// Tabla de frases. Los audios (alias vox_plr_*) los saca del juego tools/sonido/extract_player_vox.py
function load_player_vox()
{
	zm_audio::loadPlayerVoiceCategories( "gamedata/audio/zm/zm_montecalo_vox.csv" );
}

function custom_add_weapons()
{
	zm_weapons::load_weapon_spec_from_table("gamedata/weapons/zm/zm_levelcommon_weapons.csv", 1);

	// La MP40 (HG-40) viene a 5000 en la tabla base; ajustarla a precio de subfusil de pared
	w_mp40 = GetWeapon( "smg_mp40" );
	if ( IsDefined( level.zombie_weapons[ w_mp40 ] ) )
	{
		level.zombie_weapons[ w_mp40 ].cost = 1300;
		level.zombie_weapons[ w_mp40 ].ammo_cost = 650;
	}

	// La Thundergun solo se compra en el castillo: fuera de la caja misteriosa
	zm_montecalo_castillo::remove_gun_from_box();

	// Sacar GKZ-45 Mk3 y PPSh-41 de la caja (faltan sus sonidos de disparo en zm_levelcommon)
	foreach ( str_weap in array( "raygun_mark3", "smg_ppsh" ) )
	{
		w_drop = GetWeapon( str_weap );
		if ( IsDefined( level.zombie_weapons[ w_drop ] ) )
		{
			level.zombie_weapons[ w_drop ].is_in_box = false;
		}
	}

	// Anadir la Razorback (smg_longrange) a la caja en lugar de la PPSh-41
	zm_utility::include_weapon( "smg_longrange", true );
	zm_utility::include_weapon( "smg_longrange_upgraded", false );
	zm_weapons::add_zombie_weapon( "smg_longrange", "smg_longrange_upgraded", undefined, 5000, "smg", undefined, undefined, undefined, false, "" );
}

