#using scripts\codescripts\struct;
#using scripts\shared\flag_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_score;
#using scripts\zm\_zm_utility;
#using scripts\zm\_zm_montecalo_fx;
#using scripts\zm\_zm_montecalo_sentry;
#using scripts\zm\_zm_montecalo_util;

#insert scripts\shared\shared.gsh;

#precache( "fx", "electric/fx_elec_sparks_burst_sm_circuit_os" );
#precache( "fx", "fire/fx_fire_ground_rubble_50x50" );
#precache( "fx", "dlc0/light/fx_light_green_teleporter_controller_factory" );
#precache( "fx", "dlc0/light/fx_light_red_teleporter_controller_factory" );

#namespace zm_montecalo_traps;

#define TRAP_COST 1000
#define TRAP_ACTIVE_TIME 25
#define TRAP_COOLDOWN_TIME 45
#define TRAP_TICK 0.25              // cada cuanto se comprueba quien toca el volumen
#define TRAP_PLAYER_DAMAGE 15       // dano a jugadores dentro (nunca los tumba), 0 = desactivado
#define TRAP_TURRET_RANGE 800       // alcance de la Torreta de la Chicane (con linea de vision)
#define TRAP_PLAYER_DAMAGE_EVERY 1000   // ms entre descargas al mismo jugador

//*****************************************************************************
// TRAPS - Trampas comprables del circuito
//
//   chicane_trap  torreta automatica en la chicane del Paddock (gen_fase3_2.py).
//                 Sustituye a la barrera electrica (Alvaro, 24-dic-2026). El
//                 combate es el de _zm_montecalo_sentry.gsc.
//   road_trap     barrera de fuego en el hueco de la puerta 6, entre la Recta y
//                 la Carretera (place_giant_f5.py). Exige haber abierto la puerta.
//
// Radiant, por cada trampa <id> (ver RADIANT_CHECKLIST.md sec. 4):
//   trigger_use      "<id>_trigger"  uno o varios paneles de compra
//   trigger_multiple "<id>_damage"   volumen que mata, o bien
//   script_model     "<id>_gun"      torreta que dispara (entonces no hay volumen)
//   script_model     "<id>_arc"      (opcional) arcos que parpadean
//   script_struct    "<id>_fx"       (opcional) puntos donde nace el fuego
//   script_struct    "<id>_light"    (opcional) piloto verde/rojo de cada panel
//
// Mata a los zombis que tocan el volumen, o les dispara la torreta, durante
// TRAP_ACTIVE_TIME s. Como las trampas de Treyarch, la baja no da puntos ni
// cuenta para los Desafios (el atacante es el propio volumen o la torreta). El
// volumen quema a los jugadores sin tumbarlos; la torreta no les hace nada.
// Notifies: "montecalo_trap_on" ( id, jugador ), "montecalo_trap_off" ( id ).
//*****************************************************************************

function init()
{
	level._effect[ "mc_trap_spark" ]     = "electric/fx_elec_sparks_burst_sm_circuit_os";
	level._effect[ "mc_trap_fire" ]      = "fire/fx_fire_ground_rubble_50x50";
	level._effect[ "mc_trap_led_green" ] = "dlc0/light/fx_light_green_teleporter_controller_factory";
	level._effect[ "mc_trap_led_red" ]   = "dlc0/light/fx_light_red_teleporter_controller_factory";

	level.montecalo_traps_active = 0;

	level thread setup_trap( "chicane_trap", "Trampa Electrica", "mc_trap_elec_loop", "MOD_ELECTROCUTED", undefined );
	level thread setup_trap( "road_trap", "Barrera de Fuego", "mc_trap_fire_loop", "MOD_BURNED", "enter_carretera_heli" );
}

function private setup_trap( str_id, str_name, str_loop, str_mod, str_door_flag )
{
	level flag::wait_till( "initial_blackscreen_passed" );

	s_trap = SpawnStruct();
	s_trap.str_id = str_id;
	s_trap.str_name = str_name;
	s_trap.str_loop = str_loop;
	s_trap.str_mod = str_mod;
	s_trap.a_triggers = GetEntArray( str_id + "_trigger", "targetname" );
	s_trap.e_volume = GetEnt( str_id + "_damage", "targetname" );
	s_trap.e_gun = GetEnt( str_id + "_gun", "targetname" );
	s_trap.a_arcs = GetEntArray( str_id + "_arc", "targetname" );
	s_trap.a_fx = struct::get_array( str_id + "_fx", "targetname" );
	s_trap.a_lights = struct::get_array( str_id + "_light", "targetname" );
	s_trap.a_leds = [];
	s_trap.a_flames = [];
	s_trap.b_busy = true;

	if ( s_trap.a_triggers.size == 0 || ( !isdefined( s_trap.e_volume ) && !isdefined( s_trap.e_gun ) ) )
	{
		zm_montecalo_util::log( "[Traps] ", "Falta " + str_id + "_trigger, o " + str_id + "_damage / _gun, en Radiant: trampa desactivada" );
		return;
	}

	if ( isdefined( s_trap.e_gun ) )
	{
		s_trap.e_gun.v_base_angles = s_trap.e_gun.angles;
		s_trap.e_gun NotSolid();   // que nadie se enganche: no esta en el NavMesh
	}

	foreach ( e_arc in s_trap.a_arcs )
	{
		e_arc Hide();
	}

	foreach ( e_trig in s_trap.a_triggers )
	{
		e_trig SetCursorHint( "HINT_NOICON" );
		e_trig SetHintString( &"ZOMBIE_NEED_POWER" );
	}
	s_trap set_leds( "mc_trap_led_red" );

	level flag::wait_till( "power_on" );

	if ( isdefined( str_door_flag ) && level flag::exists( str_door_flag ) && !level flag::get( str_door_flag ) )
	{
		s_trap set_hint( "Abre primero el paso a la Carretera" );
		level flag::wait_till( str_door_flag );
	}

	s_trap set_ready();
	foreach ( e_trig in s_trap.a_triggers )
	{
		s_trap thread trigger_think( e_trig );
	}
}

// self = s_trap en todas las funciones de aqui abajo

function private set_ready()
{
	self.b_busy = false;
	self set_hint( "Pulsa ^3&&1^7 para activar la " + self.str_name + " [Coste: " + TRAP_COST + "]" );
	self set_leds( "mc_trap_led_green" );
}

function private set_hint( str_hint )
{
	foreach ( e_trig in self.a_triggers )
	{
		e_trig SetHintString( str_hint );
	}
}

// Piloto verde (lista) o rojo (sin corriente, activa o enfriandose) en cada panel
function private set_leds( str_fx )
{
	foreach ( e_led in self.a_leds )
	{
		if ( isdefined( e_led ) )
		{
			e_led Delete();
		}
	}
	self.a_leds = spawn_fx_anchors( self.a_lights, str_fx );
}

// Crea un anclaje con el FX en cada struct. Borrar los anclajes apaga el FX.
function private spawn_fx_anchors( a_structs, str_fx )
{
	a_anchors = [];
	if ( !isdefined( a_structs ) || a_structs.size == 0 )
	{
		return a_anchors;
	}

	foreach ( s_spot in a_structs )
	{
		e_anchor = Spawn( "script_model", s_spot.origin );
		if ( isdefined( e_anchor ) )
		{
			e_anchor.angles = ( -90, 0, 0 );
			e_anchor SetModel( "tag_origin" );
			a_anchors[ a_anchors.size ] = e_anchor;
		}
	}

	// El cliente tiene que conocer la entidad antes de recibir el FX
	util::wait_network_frame();
	foreach ( e_anchor in a_anchors )
	{
		PlayFXOnTag( level._effect[ str_fx ], e_anchor, "tag_origin" );
	}
	return a_anchors;
}

function private trigger_think( e_trig )
{
	level endon( "end_game" );

	while ( true )
	{
		e_trig waittill( "trigger", e_player );

		if ( !zm_utility::is_player_valid( e_player ) )
		{
			continue;
		}

		if ( self.b_busy )
		{
			e_player PlaySound( "mc_trap_denied" );
			wait( 0.4 );
			continue;
		}

		if ( e_player.score < TRAP_COST )
		{
			e_player PlaySound( "zmb_no_cha_ching" );
			continue;
		}

		self.b_busy = true;
		e_player zm_score::minus_to_player_score( TRAP_COST );
		e_player PlaySound( "zmb_cha_ching" );

		self set_hint( self.str_name + " activa..." );
		self set_leds( "mc_trap_led_red" );
		self run_trap( e_player );

		self set_hint( self.str_name + " en enfriamiento..." );
		wait( TRAP_COOLDOWN_TIME );

		PlaySoundAtPosition( "mc_trap_ready", e_trig.origin );
		self set_ready();
	}
}

function private run_trap( e_owner )
{
	if ( isdefined( self.e_gun ) )
	{
		self run_turret( e_owner );
		return;
	}

	n_end_time = GetTime() + ( TRAP_ACTIVE_TIME * 1000 );

	level.montecalo_traps_active++;
	zm_montecalo_fx::trap_state( true );
	level notify( "montecalo_trap_on", self.str_id, e_owner );

	v_center = self get_center();
	PlaySoundAtPosition( "mc_trap_start", v_center );
	e_sound = Spawn( "script_origin", v_center );
	e_sound PlayLoopSound( self.str_loop, 0.3 );

	self.a_flames = spawn_fx_anchors( self.a_fx, "mc_trap_fire" );
	self thread flicker_arcs();

	while ( GetTime() < n_end_time )
	{
		foreach ( e_zombie in GetAISpeciesArray( "axis", "all" ) )
		{
			if ( IsAlive( e_zombie ) && e_zombie IsTouching( self.e_volume ) )
			{
				// El Piloto recorre la Carretera: el fuego no lo elimina de golpe
				if ( IS_TRUE( e_zombie.montecalo_is_kart_boss ) && self.str_id == "road_trap" )
				{
					continue;
				}

				// Atacante = el volumen (como zm_traps): sin puntos ni baja de Desafio
				e_zombie DoDamage( e_zombie.health + 666, e_zombie.origin, self.e_volume, self.e_volume, "none", self.str_mod );
			}
		}

		self hurt_players();
		wait( TRAP_TICK );
	}

	self notify( "trap_off" );
	foreach ( e_arc in self.a_arcs )
	{
		e_arc Hide();
	}
	foreach ( e_flame in self.a_flames )
	{
		if ( isdefined( e_flame ) )
		{
			e_flame Delete();
		}
	}
	self.a_flames = [];
	e_sound StopLoopSound( 0.5 );
	e_sound thread delete_after( 1 );

	level notify( "montecalo_trap_off", self.str_id );
	level.montecalo_traps_active--;
	if ( level.montecalo_traps_active <= 0 )
	{
		zm_montecalo_fx::trap_state( false );
	}
}

// Torreta: mismos avisos y tiempos que una trampa. No llama a trap_state(), que
// en el cliente son los efectos de electricidad y fuego.
function private run_turret( e_owner )
{
	level notify( "montecalo_trap_on", self.str_id, e_owner );
	PlaySoundAtPosition( "mc_trap_start", self.e_gun.origin );

	// Sin dueno: las bajas no dan puntos y el Easter Egg reconoce a la torreta
	zm_montecalo_sentry::sentry_combat( self.e_gun, undefined, TRAP_ACTIVE_TIME, TRAP_TURRET_RANGE );

	self.e_gun RotateTo( self.e_gun.v_base_angles, 0.5 );
	level notify( "montecalo_trap_off", self.str_id );
}

// Centro de los arcos o llamas; si no hay ninguno, el primer panel
function private get_center()
{
	a_spots = self.a_arcs;
	if ( a_spots.size == 0 )
	{
		a_spots = self.a_fx;
	}
	if ( !isdefined( a_spots ) || a_spots.size == 0 )
	{
		return self.a_triggers[ 0 ].origin;
	}

	v_sum = ( 0, 0, 0 );
	foreach ( spot in a_spots )
	{
		v_sum += spot.origin;
	}
	return v_sum * ( 1.0 / a_spots.size );
}

function private delete_after( n_time )
{
	wait( n_time );
	self Delete();
}

// Dano a los jugadores dentro del volumen. Nunca baja la vida por debajo de 1.
function private hurt_players()
{
	if ( TRAP_PLAYER_DAMAGE <= 0 )
	{
		return;
	}

	n_now = GetTime();
	foreach ( e_player in GetPlayers() )
	{
		if ( !zm_utility::is_player_valid( e_player ) || !e_player IsTouching( self.e_volume ) )
		{
			continue;
		}

		if ( isdefined( e_player.montecalo_trap_next_shock ) && n_now < e_player.montecalo_trap_next_shock )
		{
			continue;
		}

		e_player.montecalo_trap_next_shock = n_now + TRAP_PLAYER_DAMAGE_EVERY;

		if ( e_player.health > TRAP_PLAYER_DAMAGE + 1 )
		{
			e_player DoDamage( TRAP_PLAYER_DAMAGE, e_player.origin );
		}
		e_player PlayRumbleOnEntity( "damage_heavy" );
	}
}

// Los arcos se encienden y apagan al azar, con chispas, mientras dure la trampa.
function private flicker_arcs()
{
	self endon( "trap_off" );

	if ( self.a_arcs.size == 0 )
	{
		return;
	}

	while ( true )
	{
		foreach ( e_arc in self.a_arcs )
		{
			if ( RandomInt( 100 ) < 60 )
			{
				e_arc Show();
			}
			else
			{
				e_arc Hide();
			}
		}

		if ( RandomInt( 100 ) < 35 )
		{
			e_arc = self.a_arcs[ RandomInt( self.a_arcs.size ) ];
			PlayFX( level._effect[ "mc_trap_spark" ], e_arc.origin );
		}

		wait( RandomFloatRange( 0.05, 0.2 ) );
	}
}
