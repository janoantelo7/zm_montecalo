#using scripts\shared\array_shared;
#using scripts\shared\flag_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_powerups;
#using scripts\zm\_zm_score;
#using scripts\zm\_zm_utility;

#insert scripts\shared\shared.gsh;

#namespace zm_moontecalo_crystals;

//*****************************************************************************
// CRYSTALS - Cristales de Eter Oscuro destructibles
//
// Radiant: script_model con targetname "aether_crystal" (script_int = vida).
// No hace falta ninguna entidad nueva para el pulido: todo es script y usa
// sonidos y efectos que ya trae BO3.
//*****************************************************************************

// --- Ajustes de balance ------------------------------------------------------
#define CRYSTAL_DEFAULT_HP        100
#define CRYSTAL_BONUS_POINTS      500
// Cristales necesarios para desbloquear el PaP. 0 = todos los colocados.
// (El GDD pone como ejemplo 3.)
#define CRYSTALS_REQUIRED         0
// Probabilidad (0-100) de que el cristal suelte un Power-Up en vez de puntos.
#define CRYSTAL_POWERUP_CHANCE    50

// --- Sonidos (alias que ya trae BO3) ----------------------------------------
#define CRYSTAL_SND_HIT           "zmb_no_cha_ching"
#define CRYSTAL_SND_BREAK         "zmb_perks_packa_ready"
#define CRYSTAL_SND_UNLOCK        "zmb_cha_ching"
// Zumbido en bucle del GDD. Vacio = sin zumbido. Cuando exista un alias
// propio (p.ej. "zmb_moontecalo_crystal_hum" en user_aliases.csv), ponerlo aqui.
#define CRYSTAL_SND_HUM_LOOP      ""

// --- Efectos (claves de level._effect que registra _zm_powerups) ------------
// Si la clave no existe en esta version, simplemente no se reproduce nada.
#define CRYSTAL_FX_BREAK          "powerup_grabbed"
// Brillo permanente. Vacio = sin brillo (el de los power-ups es verde y el
// GDD pide morado; mejor dejarlo apagado hasta tener un FX propio).
#define CRYSTAL_FX_IDLE           ""

// Segundos minimos entre avisos de "se agrieta" al mismo jugador.
// (El sonido de golpe solo suena al agrietarse, no en cada bala.)
#define CRYSTAL_HIT_MSG_COOLDOWN  1.5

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
	level.moontecalo_crystals_destroyed = 0;

	level.moontecalo_crystals_required = a_crystals.size;
	if ( CRYSTALS_REQUIRED > 0 && CRYSTALS_REQUIRED < a_crystals.size )
	{
		level.moontecalo_crystals_required = CRYSTALS_REQUIRED;
	}

	foreach ( e_crystal in a_crystals )
	{
		e_crystal thread crystal_think();
	}

	level thread announce_crystals();
}

// Aviso inicial para que los jugadores sepan que hay algo que buscar.
function private announce_crystals()
{
	wait( 8.0 );
	IPrintLn( "^5Cristales de Eter Oscuro detectados en el circuito: " + level.moontecalo_crystals_required + " alimentan el Pack-a-Punch." );
}

//*****************************************************************************
// CADA CRISTAL
//*****************************************************************************

function private crystal_think()
{
	self SetCanDamage( true );

	n_hp_max = CRYSTAL_DEFAULT_HP;
	if ( isdefined( self.script_int ) && self.script_int > 0 )
	{
		n_hp_max = self.script_int;
	}
	n_hp = n_hp_max;

	self.v_home = self.origin;
	self crystal_start_idle();

	// 0 = intacto, 1 = agrietado, 2 = a punto de romper
	n_stage = 0;

	while ( n_hp > 0 )
	{
		self waittill( "damage", n_damage, e_attacker, v_dir, v_point, str_mod );

		if ( !isdefined( e_attacker ) || !IsPlayer( e_attacker ) )
		{
			continue;
		}

		n_hp -= n_damage;

		if ( n_hp <= 0 )
		{
			break;
		}

		self thread crystal_hit_jolt();

		n_new_stage = 0;
		if ( n_hp <= n_hp_max * 0.33 )
		{
			n_new_stage = 2;
		}
		else if ( n_hp <= n_hp_max * 0.66 )
		{
			n_new_stage = 1;
		}

		if ( n_new_stage > n_stage )
		{
			n_stage = n_new_stage;
			self PlaySound( CRYSTAL_SND_HIT );
			e_attacker crystal_hit_message( n_stage );
		}
	}

	crystal_break( e_attacker );
}

function private crystal_start_idle()
{
	if ( CRYSTAL_SND_HUM_LOOP != "" )
	{
		self PlayLoopSound( CRYSTAL_SND_HUM_LOOP );
	}

	if ( CRYSTAL_FX_IDLE != "" && isdefined( level._effect ) && isdefined( level._effect[ CRYSTAL_FX_IDLE ] ) )
	{
		PlayFXOnTag( level._effect[ CRYSTAL_FX_IDLE ], self, "tag_origin" );
	}
}

// Pequena sacudida al recibir dano, para que se note el impacto.
function private crystal_hit_jolt()
{
	self endon( "death" );
	self notify( "crystal_jolt" );
	self endon( "crystal_jolt" );

	v_offset = ( RandomFloatRange( -1.5, 1.5 ), RandomFloatRange( -1.5, 1.5 ), RandomFloatRange( 0, 1.5 ) );
	self MoveTo( self.v_home + v_offset, 0.05 );
	wait( 0.05 );
	self MoveTo( self.v_home, 0.1 );
}

// Mensaje solo para el jugador que dispara (no para todos).
function private crystal_hit_message( n_stage )
{
	if ( isdefined( self.moontecalo_crystal_msg_time ) && GetTime() - self.moontecalo_crystal_msg_time < CRYSTAL_HIT_MSG_COOLDOWN * 1000 )
	{
		return;
	}
	self.moontecalo_crystal_msg_time = GetTime();

	if ( n_stage == 1 )
	{
		self IPrintLn( "^5El cristal se agrieta..." );
	}
	else
	{
		self IPrintLn( "^6El cristal esta a punto de romperse!" );
	}
}

function private crystal_break( e_attacker )
{
	v_origin = self.origin;

	self StopLoopSound();
	self PlaySound( CRYSTAL_SND_BREAK );

	if ( isdefined( level._effect ) && isdefined( level._effect[ CRYSTAL_FX_BREAK ] ) )
	{
		PlayFX( level._effect[ CRYSTAL_FX_BREAK ], v_origin );
	}
	Earthquake( 0.2, 0.6, v_origin, 400 );

	self Delete();

	grant_crystal_reward( e_attacker, v_origin );

	level.moontecalo_crystals_destroyed++;
	level notify( "moontecalo_crystal_destroyed", v_origin );

	if ( level flag::get( "pap_unlocked" ) )
	{
		// Ya desbloqueado (CRYSTALS_REQUIRED menor que el total): solo premio.
		IPrintLnBold( "Cristal de Eter Oscuro destruido" );
		return;
	}

	IPrintLnBold( "Cristal de Eter Oscuro destruido (" + level.moontecalo_crystals_destroyed + "/" + level.moontecalo_crystals_required + ")" );

	if ( level.moontecalo_crystals_destroyed >= level.moontecalo_crystals_required )
	{
		crystals_unlock_pap();
	}
}

function private crystals_unlock_pap()
{
	level flag::set( "pap_unlocked" );

	foreach ( e_player in GetPlayers() )
	{
		e_player PlayLocalSound( CRYSTAL_SND_UNLOCK );
	}

	foreach ( e_player in GetPlayers() )
	{
		Earthquake( 0.35, 2.0, e_player.origin, 200 );
	}

	b_power = false;
	if ( level flag::exists( "power_on" ) && level flag::get( "power_on" ) )
	{
		b_power = true;
	}

	if ( b_power )
	{
		IPrintLnBold( "Energia del Eter canalizada: compuerta del Pack-a-Punch desbloqueada" );
	}
	else
	{
		IPrintLnBold( "Energia del Eter canalizada. Falta la electricidad para abrir el Pack-a-Punch" );
	}
}

function private grant_crystal_reward( e_player, v_origin )
{
	if ( RandomInt( 100 ) < CRYSTAL_POWERUP_CHANCE )
	{
		a_powerups = array( "full_ammo", "double_points", "insta_kill", "nuke" );
		str_drop = array::random( a_powerups );
		level thread zm_powerups::specific_powerup_drop( str_drop, v_origin );
	}
	else if ( zm_utility::is_player_valid( e_player ) )
	{
		e_player zm_score::add_to_player_score( CRYSTAL_BONUS_POINTS );
		e_player IPrintLn( "^2+" + CRYSTAL_BONUS_POINTS + " Eter" );
	}
}
