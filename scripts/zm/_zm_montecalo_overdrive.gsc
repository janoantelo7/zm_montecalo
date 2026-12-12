#using scripts\shared\flag_shared;
#using scripts\shared\laststand_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_utility;
#using scripts\zm\_zm_montecalo_craftables;
#using scripts\zm\_zm_montecalo_util;

#insert scripts\shared\shared.gsh;

#namespace zm_montecalo_overdrive;

#define OVERDRIVE_RECIPE_ID      "overdrive"
#define OVERDRIVE_BENCH          "craft_bench_overdrive"
#define NITRO_COST               750
#define NITRO_DURATION           20     // segundos de buff
#define NITRO_PLAYER_COOLDOWN    60     // segundos por jugador desde que lo compra
#define NITRO_SPEED_SCALE        1.3    // multiplicador de velocidad durante el buff
#define NITRO_BASE_SCALE         1.0    // valor al que se restaura
#define NITRO_SOUND              "zmb_perks_packa_ready"
#define OVERDRIVE_LOG_PREFIX     "[Nitro] "

//*****************************************************************************
// OVERDRIVE - Estacion de Sobrecarga / Nitro de Paddock (receta "overdrive")
//
// Piezas: tank, injector, valve. Mesa: craft_bench_overdrive.
// Construida, la propia mesa vende "Nitro de Circuito": NITRO_DURATION s de
// velocidad x NITRO_SPEED_SCALE (SetMoveSpeedScale). Cooldown individual por
// jugador. Se restaura NITRO_BASE_SCALE al expirar, al caer abatido o al
// desconectarse.
//
// Uso: init() DESPUES de zm_montecalo_craftables::init().
//*****************************************************************************

function init()
{
	s_recipe = zm_montecalo_craftables::register_recipe( OVERDRIVE_RECIPE_ID, "Estacion de Nitro", OVERDRIVE_BENCH, &on_overdrive_built );
	zm_montecalo_craftables::add_part( s_recipe, "tank",     "Deposito de Nitro", undefined );
	zm_montecalo_craftables::add_part( s_recipe, "injector", "Inyector",          undefined );
	zm_montecalo_craftables::add_part( s_recipe, "valve",    "Valvula",           undefined );
}

function private log( str_msg )
{
	zm_montecalo_util::log( OVERDRIVE_LOG_PREFIX, str_msg );
}

// Callback de la receta: cada mesa pasa a vender el Nitro.
function private on_overdrive_built( a_benches, e_builder )
{
	foreach ( e_bench in a_benches )
	{
		e_bench thread nitro_station_think();
	}
}

// self = trigger_use de la mesa
function private nitro_station_think()
{
	level endon( "end_game" );

	self SetHintString( "Pulsa ^3&&1^7 para Nitro de Circuito [Coste: " + NITRO_COST + "]" );

	while ( true )
	{
		self waittill( "trigger", e_player );

		if ( !zm_utility::is_player_valid( e_player ) )
		{
			continue;
		}

		if ( IS_TRUE( e_player.montecalo_nitro_active ) )
		{
			e_player IPrintLnBold( "Ya tienes el Nitro activo" );
			continue;
		}

		n_wait = get_cooldown_left( e_player );
		if ( n_wait > 0 )
		{
			e_player IPrintLnBold( "Nitro recargando: " + n_wait + "s" );
			continue;
		}

		if ( !zm_montecalo_util::try_buy( e_player, NITRO_COST ) )
		{
			continue;
		}

		e_player.montecalo_nitro_next_time = GetTime() + ( NITRO_PLAYER_COOLDOWN * 1000 );
		e_player thread apply_nitro();
	}
}

// Segundos (redondeo hacia arriba) que le quedan al jugador para volver a comprar.
function private get_cooldown_left( e_player )
{
	if ( !isdefined( e_player.montecalo_nitro_next_time ) )
	{
		return 0;
	}

	n_left_ms = e_player.montecalo_nitro_next_time - GetTime();
	if ( n_left_ms <= 0 )
	{
		return 0;
	}

	return Int( ( n_left_ms + 999 ) / 1000 );
}

// self = jugador
function private apply_nitro()
{
	self endon( "disconnect" );

	self.montecalo_nitro_active = true;
	self SetMoveSpeedScale( NITRO_SPEED_SCALE );
	zm_montecalo_util::play_sound_safe( self, NITRO_SOUND );
	self IPrintLnBold( "Nitro de Circuito activado! (" + NITRO_DURATION + "s)" );
	log( self.playername + " activa el Nitro" );

	n_end_time = GetTime() + ( NITRO_DURATION * 1000 );
	b_downed = false;

	while ( GetTime() < n_end_time )
	{
		if ( self laststand::player_is_in_laststand() || !IsAlive( self ) )
		{
			b_downed = true;
			break;
		}

		wait( 0.25 );
	}

	self SetMoveSpeedScale( NITRO_BASE_SCALE );
	self.montecalo_nitro_active = false;

	if ( b_downed )
	{
		self IPrintLnBold( "Has perdido el Nitro al caer" );
	}
	else
	{
		self IPrintLnBold( "Nitro de Circuito agotado" );
	}
}
