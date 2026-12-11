#using scripts\shared\array_shared;
#using scripts\shared\flag_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_powerups;
#using scripts\zm\_zm_score;
#using scripts\zm\_zm_utility;

#insert scripts\shared\shared.gsh;

#namespace zm_moontecalo_crystals;

#define CRYSTAL_DEFAULT_HP 100
#define CRYSTAL_BONUS_POINTS 500

//*****************************************************************************
// CRYSTALS - Cristales de Eter Oscuro destructibles
//*****************************************************************************

function init()
{
	if ( !level flag::exists( "pap_unlocked" ) )
	{
		level flag::init( "pap_unlocked" );
	}

	level thread watch_crystals();
}

function private watch_crystals()
{
	level flag::wait_till( "initial_blackscreen_passed" );

	a_crystals = GetEntArray( "aether_crystal", "targetname" );
	if ( !isdefined( a_crystals ) || a_crystals.size == 0 )
	{
		// Sin cristales colocados en Radiant (p.ej. blockout temprano) el PaP
		// quedaria bloqueado para siempre: lo desbloqueamos directamente.
		level flag::set( "pap_unlocked" );
		return;
	}

	level.moontecalo_crystals_total = a_crystals.size;
	level.moontecalo_crystals_remaining = a_crystals.size;

	foreach ( e_crystal in a_crystals )
	{
		e_crystal thread crystal_think();
	}
}

function private crystal_think()
{
	self SetCanDamage( true );
	n_hp = CRYSTAL_DEFAULT_HP;
	if ( isdefined( self.script_int ) && self.script_int > 0 )
	{
		n_hp = self.script_int;
	}

	while ( n_hp > 0 )
	{
		self waittill( "damage", n_damage, e_attacker, v_dir, v_point, str_mod );

		if ( !isdefined( e_attacker ) || !IsPlayer( e_attacker ) )
		{
			continue;
		}

		n_hp -= n_damage;
	}

	v_origin = self.origin;
	self PlaySound( "zmb_perks_packa_ready" );
	self Delete();

	grant_crystal_reward( e_attacker, v_origin );

	level.moontecalo_crystals_remaining--;
	n_destroyed = level.moontecalo_crystals_total - level.moontecalo_crystals_remaining;

	IPrintLnBold( "Cristal de Eter Oscuro destruido (" + n_destroyed + "/" + level.moontecalo_crystals_total + ")" );

	if ( level.moontecalo_crystals_remaining <= 0 )
	{
		level flag::set( "pap_unlocked" );
		IPrintLnBold( "Energia del Eter canalizada: compuerta del Pack-a-Punch desbloqueada" );
	}
}

function private grant_crystal_reward( e_player, v_origin )
{
	// 50% de probabilidad de soltar un Power-Up, 50% puntos extra directos
	if ( RandomInt( 100 ) < 50 )
	{
		a_powerups = array( "full_ammo", "double_points", "insta_kill", "nuke" );
		str_drop = array::random( a_powerups );
		level thread zm_powerups::specific_powerup_drop( str_drop, v_origin );
	}
	else if ( zm_utility::is_player_valid( e_player ) )
	{
		e_player zm_score::add_to_player_score( CRYSTAL_BONUS_POINTS );
	}
}
