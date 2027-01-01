#using scripts\codescripts\struct;
#using scripts\shared\audio_shared;
#using scripts\shared\callbacks_shared;
#using scripts\shared\clientfield_shared;
#using scripts\shared\exploder_shared;
#using scripts\shared\scene_shared;
#using scripts\shared\util_shared;

#insert scripts\shared\shared.gsh;
#insert scripts\shared\version.gsh;

#using scripts\zm\_load;
#using scripts\zm\_zm_weapons;

//Perks: seis con maquina propia (Juggernog, Speed Cola, Quick Revive, Double Tap 2, Stamin-Up, Mule Kick)
// y tres que solo salen en la Wunderfizz (Deadshot, Widow's Wine, Electric Cherry).
// La lista tiene que ser la misma en zm_montecalo.gsc y zm_montecalo.csc.
#using scripts\zm\_zm_pack_a_punch;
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

//Traps
#using scripts\zm\_zm_trap_electric;

#using scripts\zm\zm_usermap;

// Gran hoguera de neumaticos del Paddock
#using scripts\zm\_zm_montecalo_tyre_pyre;

// Modulo cliente de Montecalo (Luna de Sangre, relampagos, feedback)
#using scripts\zm\_zm_montecalo_fx;
#using scripts\zm\_zm_montecalo_kart_boss;

function main()
{
	zm_usermap::main();

	include_weapons();
	
	util::waitforclient( 0 );
}

function include_weapons()
{
	zm_weapons::load_weapon_spec_from_table("gamedata/weapons/zm/zm_levelcommon_weapons.csv", 1);

	// Mantener el coste del HUD sincronizado con zm_montecalo.gsc para la MP40 de pared
	if ( IsDefined( level.weapon_costs ) && IsDefined( level.weapon_costs[ "smg_mp40" ] ) )
	{
		level.weapon_costs[ "smg_mp40" ].cost = 1300;
		level.weapon_costs[ "smg_mp40" ].ammo_cost = 650;
	}
}
