#using scripts\codescripts\struct;
#using scripts\shared\array_shared;
#using scripts\shared\clientfield_shared;
#using scripts\shared\flag_shared;
#using scripts\shared\laststand_shared;
#using scripts\shared\math_shared;
#using scripts\shared\system_shared;
#using scripts\shared\util_shared;
#using scripts\shared\ai\zombie_utility;
#using scripts\zm\_zm;
#using scripts\zm\_zm_powerups;
#using scripts\zm\_zm_score;
#using scripts\zm\_zm_zonemgr;
#using scripts\zm\_zm_montecalo_bus;
#using scripts\zm\_zm_montecalo_cleanup;

#insert scripts\shared\shared.gsh;
#insert scripts\shared\version.gsh;

#using_animtree( "zm_montecalo_kart" );

#precache( "model", "mc_prop_kart_boss" );
#precache( "model", "mc_char_kart_pilot" );
#precache( "model", "tag_origin" );
#precache( "fx", "smoke/fx_smk_line_25_black" );
#precache( "fx", "fire/fx_fire_barrel_30x30" );
#precache( "fx", "fire/fx_fire_barrel_embers_30x30" );
#precache( "fx", "fire/fx_fire_vehicle_sector" );
#precache( "xanim", "mc_xa_kart_drive" );
#precache( "xanim", "mc_xa_kart_drive_l" );
#precache( "xanim", "mc_xa_kart_drive_r" );
#precache( "xanim", "mc_xa_kart_death" );
#precache( "xanim", "mc_xa_kart_pilot_drive" );
#precache( "xanim", "mc_xa_kart_pilot_drive_l" );
#precache( "xanim", "mc_xa_kart_pilot_drive_r" );
#precache( "xanim", "mc_xa_kart_pilot_pain" );
#precache( "xanim", "mc_xa_kart_pilot_attack" );
#precache( "xanim", "mc_xa_kart_pilot_eject" );
#precache( "xanim", "mc_xa_kart_pilot_slump" );

#namespace zm_montecalo_kart_boss;

//*****************************************************************************
// MINI-JEFE "EL PILOTO" - zombi en kart
//
// Idea: un zombi piloto con casco y mono que persigue a los jugadores montado
// en un kart oxidado que echa humo y fuego por el escape.
//
// Como funciona (truco habitual en mods de BO3, sin vehiculo real):
//   1. "Cerebro": un zombi normal sacado de level.zombie_spawners, oculto
//      (Hide) y en sprint acelerado. Usa el NavMesh como cualquier zombi, asi
//      que persigue bien, cruza puertas abiertas y no se atasca como un
//      vehiculo con IA. Sus hitboxes siguen recibiendo los disparos.
//   2. Kart: script_model "mc_prop_kart_boss" enganchado con LinkTo al
//      tag_origin del cerebro, con el morro (+X) hacia donde corre el zombi.
//      Tiene huesos: giran las 4 ruedas, la direccion y el volante.
//   3. Piloto: script_model "mc_char_kart_pilot", sentado, con las manos en el
//      volante y casco abierto. Comparte origen con el kart.
//      Los dos llevan animaciones propias (arbol animtrees/zm_montecalo_kart.atr):
//      recta, curva a cada lado, golpe, embestida y muerte. kart_drive_think
//      elige cual segun como gira y corre el cerebro, y las reproduce el
//      cliente (_zm_montecalo_kart_boss.csc). Modelos y animaciones
//      salen de tools/blender/gen_kart_boss.py (movimientos: kart_boss_anim.py).
//   4. FX: humo negro siempre y fuego + brasas en el escape (los mismos FX
//      de los karts destruidos, _zm_montecalo_fx.gsc).
//   5. Sonido: arranque + motor en bucle sobre el kart y petardazo al morir
//      (alias propios; BO3 no trae ningun motor de coche cargado en Zombies).
//
// Cuando aparece: la primera vez en la ronda 12 (gancho de
// _zm_montecalo_rounds.gsc) y despues cada 5-7 rondas. Nunca en ronda de
// perros (se aplaza a la siguiente). Sale a mitad de ronda, junto a los
// zombis normales, y la ronda no termina hasta que muere (como el Panzer).
// Sale donde haya jugadores, circuito o castillo, y si su lado se vacia los sigue.
//
// Vida propia: la vida real del actor no se usa; un callback de dano lleva un
// contador aparte, asi el Insta-Kill y la Nuke solo le quitan un poco.
//
// Recompensa: puntos a todos los jugadores vivos + Max Ammo donde muere.
//
// Notifies: level "montecalo_kart_boss_spawned" (ai) y
//           level "montecalo_kart_boss_killed" (origin, attacker).
//
// Uso: zm_montecalo_kart_boss::init() DESPUES de zm_montecalo_rounds::init().
//*****************************************************************************

// --- Ajustes de balance (cambiar aqui, no en el codigo) ---------------------
#define KART_FIRST_ROUND_FALLBACK  12     // Solo si el gancho de rounds no existe
#define KART_REPEAT_MIN            5      // Rondas entre apariciones (minimo)
#define KART_REPEAT_MAX            8      // RandomIntRange: max excluido (5-7)
#define KART_SPAWN_DELAY_MIN       12     // Segundos tras empezar la ronda
#define KART_SPAWN_DELAY_MAX       25
#define KART_SECOND_KART_ROUND     25     // Desde aqui salen 2 karts con 3+ jugadores
#define KART_HEALTH_ZOMBIE_MULT    12     // Vida = zombie_health * MULT + BASE
#define KART_HEALTH_BASE           2500
#define KART_HEALTH_PER_PLAYER     0.75   // +75 % de vida por cada jugador extra
#define KART_HEALTH_BUFFER         100000 // Vida "falsa" del actor (no tocar)
#define KART_ANIM_RATE_BASE        0.85   // Ritmo del sprint hasta ronda 12 (1.02 era demasiado rapido)
#define KART_ANIM_RATE_PER_ROUND   0.005  // Escalado suave desde la ronda 12
#define KART_ANIM_RATE_MAX         0.95   // Tope en rondas altas (ronda 32+)
#define KART_KILL_POINTS           500    // Puntos para cada jugador vivo
// Thundergun: sin esto lo mataria de un disparo (dano = vida del actor + 666)
#define KART_THUNDERGUN_NEAR       0.25   // Fraccion de su vida, disparo de cerca
#define KART_THUNDERGUN_FAR        0.05   // Fraccion de su vida, solo empujon

// Version reforzada: jefe final del Easter Egg (spawn_kart_boss( true ))
#define KART_EEGG_HEALTH_MULT      2.0    // Vida respecto al Piloto normal de esa ronda
#define KART_EEGG_SCALE            1.15   // Tamano del kart y del piloto

// Atropello: dano al jugador que este delante del kart mientras corre
#define KART_RAM_RADIUS            56
#define KART_RAM_HEIGHT            48
#define KART_RAM_MIN_SPEED         100    // unidades/s minimas para atropellar
#define KART_RAM_DAMAGE            55
#define KART_RAM_COOLDOWN_MS       1500
#define KART_RAM_PUSH              320

// --- Aspecto (offsets en el espacio local del cerebro: X delante, Z arriba) -
// Los dos modelos comparten origen: suelo, centro del kart.
#define KART_MODEL                 "mc_prop_kart_boss"
#define KART_PILOT_MODEL           "mc_char_kart_pilot"
#define KART_OFFSET                ( 0, 0, 0 )
#define KART_EXHAUST_OFFSET        ( -36.9, -21, 23.6 )    // Boca del escape
#define KART_HIDE_BRAIN            1      // 0 = ver el zombi cerebro (depurar)
#define KART_SOLID                 0      // 1 = el kart bloquea al jugador

// --- Animacion --------------------------------------------------------------
#define KART_ANIM_SPEED            198    // unidades/s a las que las ruedas giran a ritmo 1
#define KART_ANIM_WHEEL_MIN        0.05   // Ritmo del kart parado (0 lo congelaria del todo)
#define KART_ANIM_WHEEL_MAX        2.0
#define KART_ANIM_PILOT_MIN        0.85   // Mantiene las convulsiones intensas incluso al frenar cerca del jugador
#define KART_ANIM_PILOT_MAX        1.5
#define KART_ANIM_TURN_ON          50     // Grados/s para entrar en la animacion de curva
#define KART_ANIM_TURN_OFF         20     // Grados/s para volver a la recta
#define KART_ANIM_RATE_STEPS       15.5   // 31 / 2.0: ritmo -> clientfield de 5 bits (igual en el .csc)
#define KART_ANIM_BLEND            0.25   // Segundos de mezcla entre recta y curva
#define KART_PAIN_COOLDOWN_MS      1500
#define KART_ATTACK_RANGE          150    // Zarpazo si hay un jugador delante a esta distancia
#define KART_ATTACK_COOLDOWN_MS    2500
#define KART_EJECT_DIST            125    // Donde cae el piloto (EJECT_DIST de kart_boss_anim.py)
#define KART_EJECT_MARGIN          40     // Hueco libre de mas para que no atraviese una valla
#define KART_WRECK_TIME            12     // Segundos que se quedan los restos

// Sonido del motor (alias de sound/aliases/zm_montecalo_aliases.csv; WAV
// generados por tools/sonido/gen_kart_engine.py). "" = sin sonido.
#define KART_SND_ENGINE_LOOP       "mc_kart_boss_engine_loop"
#define KART_SND_ENGINE_START      "mc_kart_boss_engine_start"
#define KART_SND_ENGINE_DEATH      "mc_kart_boss_engine_death"

// Structs opcionales de Radiant (los mismos que el gancho de rounds)
#define KART_SPAWN_TARGETNAME      "montecalo_miniboss_spawn"
#define KART_SPAWN_MIN_DIST        400    // No salir encima de un jugador
#define KART_CASTLE_CLEARANCE      30     // Castillo: hueco libre alrededor en el NavMesh (que ya deja unas 15 u. a los muros)

// Las animaciones se ven porque las reproduce el cliente: el servidor le manda
// ritmo y numero de animacion (_zm_montecalo_kart_boss.csc, mismos bits y orden)
function autoexec __init__sytem__()
{
	system::register( "zm_montecalo_kart_boss", &__init__, undefined, undefined );
}

function __init__()
{
	clientfield::register( "scriptmover", "montecalo_kart_rate", VERSION_SHIP, 5, "int" );
	clientfield::register( "scriptmover", "montecalo_kart_anim", VERSION_SHIP, 4, "int" );
}

function init()
{
	level.montecalo_kart_bosses = [];
	level.montecalo_kart_next_round = undefined;

	zm::register_actor_damage_callback( &kart_boss_damage_callback );

	// Primera aparicion: gancho de la ronda 12 de _zm_montecalo_rounds.gsc
	level.montecalo_miniboss_spawn_func = &on_miniboss_round;

	level thread watch_kart_rounds();

	/#
	level thread dev_commands_think();
	#/
}

//*****************************************************************************
// RONDAS
//*****************************************************************************

// Llamado por zm_montecalo_rounds en la ronda del mini-jefe (una vez)
function on_miniboss_round( a_spawns )
{
	if ( is_dog_round() )
	{
		// Se aplaza: la vigilancia de rondas lo sacara en la siguiente
		level.montecalo_kart_next_round = level.round_number + 1;
		return;
	}

	level.montecalo_kart_next_round = level.round_number + RandomIntRange( KART_REPEAT_MIN, KART_REPEAT_MAX );
	level thread kart_round_spawn();
}

function private watch_kart_rounds()
{
	level flag::wait_till( "initial_blackscreen_passed" );

	while ( true )
	{
		level waittill( "start_of_round" );

		n_round = level.round_number;
		if ( !isdefined( n_round ) )
		{
			continue;
		}

		// Respaldo: si el gancho de rounds no llego a dispararse (otro modulo
		// reasigno level.montecalo_miniboss_spawn_func), la primera aparicion
		// sale en KART_FIRST_ROUND_FALLBACK + 1.
		if ( !isdefined( level.montecalo_kart_next_round ) )
		{
			if ( n_round > KART_FIRST_ROUND_FALLBACK )
			{
				level.montecalo_kart_next_round = n_round;
			}
			else
			{
				continue;
			}
		}

		if ( n_round < level.montecalo_kart_next_round )
		{
			continue;
		}

		if ( is_dog_round() )
		{
			level.montecalo_kart_next_round = n_round + 1;
			continue;
		}

		level.montecalo_kart_next_round = n_round + RandomIntRange( KART_REPEAT_MIN, KART_REPEAT_MAX );
		level thread kart_round_spawn();
	}
}

function private is_dog_round()
{
	if ( level flag::exists( "dog_round" ) && level flag::get( "dog_round" ) )
	{
		return true;
	}
	return false;
}

function private kart_round_spawn()
{
	level endon( "end_game" );

	wait( RandomFloatRange( KART_SPAWN_DELAY_MIN, KART_SPAWN_DELAY_MAX ) );

	// Con todos de viaje en el autobus espera a que baje alguno
	while ( zm_montecalo_cleanup::get_spawn_players().size == 0 )
	{
		wait( 0.5 );
	}

	n_karts = 1;
	if ( level.round_number >= KART_SECOND_KART_ROUND && GetPlayers().size >= 3 )
	{
		n_karts = 2;
	}

	IPrintLnBold( "Se oye un motor petardeando... El Piloto ha salido a pista!" );

	for ( i = 0; i < n_karts; i++ )
	{
		spawn_kart_boss();
		wait( 4 );
	}
}

//*****************************************************************************
// SPAWN
//*****************************************************************************

// b_reinforced = true: version del Easter Egg (mas vida, mas grande y solo le
// hacen dano los jugadores: la trampa de la chicane no lo elimina de golpe).
function spawn_kart_boss( b_reinforced )
{
	if ( !isdefined( level.zombie_spawners ) || level.zombie_spawners.size == 0 )
	{
		/# IPrintLn( "kart_boss: no hay zombie_spawners activos" ); #/
		return undefined;
	}

	v_spawn = get_kart_spawn_origin();
	if ( !isdefined( v_spawn ) )
	{
		/# IPrintLn( "kart_boss: no hay punto de spawn valido" ); #/
		return undefined;
	}

	// Punto de spawn propio de tipo "spawn_location": el zombi aparece sin
	// animacion de salir del suelo (move_zombie_spawn_location de _zm_utility).
	s_spot = SpawnStruct();
	s_spot.origin = v_spawn;
	s_spot.angles = ( 0, RandomInt( 360 ), 0 );
	s_spot.script_noteworthy = "spawn_location";
	s_spot.script_string = "find_flesh";

	sp_zombie = array::random( level.zombie_spawners );
	ai = zombie_utility::spawn_zombie( sp_zombie, sp_zombie.targetname, s_spot );
	if ( !isdefined( ai ) )
	{
		return undefined;
	}

	if ( KART_HIDE_BRAIN )
	{
		ai.dontShow = true; // move_zombie_spawn_location no le hara Show()
	}

	ai.montecalo_kart_reinforced = IS_TRUE( b_reinforced );
	ai thread kart_boss_setup( s_spot );
	return ai;
}

// Mismas reglas que los zombis normales (_zm_montecalo_cleanup.gsc): sale en el circuito o en
// el castillo, en el lado de un jugador al azar. undefined si todos van de viaje en el autobus.
// Prioridad: structs de Radiant en zona activa > dog_location > riser
function private get_kart_spawn_origin()
{
	a_players = zm_montecalo_cleanup::get_spawn_players();
	if ( a_players.size == 0 )
	{
		return undefined;
	}
	e_any = array::random( a_players );
	b_castle = zm_montecalo_bus::is_castle_side( e_any.origin );
	a_players = zm_montecalo_cleanup::keep_side( a_players, b_castle );

	a_candidates = [];

	a_structs = struct::get_array( KART_SPAWN_TARGETNAME, "targetname" );
	foreach ( s in zm_montecalo_cleanup::keep_side( a_structs, b_castle ) )
	{
		str_zone = zm_zonemgr::get_zone_from_position( s.origin + ( 0, 0, 32 ), false );
		if ( isdefined( str_zone ) )
		{
			a_candidates[ a_candidates.size ] = s.origin;
		}
	}

	if ( a_candidates.size == 0 )
	{
		a_spots = zm_montecalo_cleanup::side_spots( level.zm_loc_types[ "dog_location" ], b_castle, "dog_location" );
		foreach ( s in a_spots )
		{
			// En el castillo hay rincones donde el kart no cabe
			if ( !b_castle || isdefined( GetClosestPointOnNavMesh( s.origin, 24, KART_CASTLE_CLEARANCE ) ) )
			{
				a_candidates[ a_candidates.size ] = s.origin;
			}
		}
	}

	if ( a_candidates.size == 0 )
	{
		foreach ( s in zm_montecalo_cleanup::side_spots( level.zm_loc_types[ "zombie_location" ], b_castle, "zombie_location" ) )
		{
			if ( isdefined( s.script_noteworthy ) && IsSubStr( s.script_noteworthy, "riser_location" ) )
			{
				a_candidates[ a_candidates.size ] = s.origin;
			}
		}
	}

	if ( a_candidates.size == 0 )
	{
		return undefined;
	}

	// Elegir el mas cercano a algun jugador pero no encima de el
	v_best = undefined;
	n_best = undefined;
	foreach ( v in a_candidates )
	{
		n_closest = undefined;
		foreach ( e_player in a_players )
		{
			n_dist = Distance2D( v, e_player.origin );
			if ( !isdefined( n_closest ) || n_dist < n_closest )
			{
				n_closest = n_dist;
			}
		}

		if ( !isdefined( n_closest ) || n_closest < KART_SPAWN_MIN_DIST )
		{
			continue;
		}

		if ( !isdefined( n_best ) || n_closest < n_best )
		{
			n_best = n_closest;
			v_best = v;
		}
	}

	if ( !isdefined( v_best ) )
	{
		v_best = array::random( a_candidates );
	}

	return v_best;
}

// self = cerebro. Si en su lado no queda nadie, pasa cerca de donde haya jugadores con la vida que le
// quede. Mientras todos van en el autobus espera donde este.
function private kart_follow_players()
{
	self endon( "death" );

	while ( true )
	{
		wait( 1 );

		if ( IS_TRUE( self.montecalo_kart_dying ) || zm_montecalo_bus::is_anyone_on_side( self.origin ) )
		{
			continue;
		}

		v_spot = get_kart_spawn_origin();
		if ( !isdefined( v_spot ) || zm_montecalo_bus::is_castle_side( v_spot ) == zm_montecalo_bus::is_castle_side( self.origin ) )
		{
			continue;
		}

		self ForceTeleport( v_spot, self.angles );
		if ( KART_SND_ENGINE_START != "" && isdefined( self.e_kart ) )
		{
			self.e_kart PlaySound( KART_SND_ENGINE_START );
		}
	}
}

//*****************************************************************************
// MONTAJE DEL KART
//*****************************************************************************

function private kart_boss_setup( s_spot )
{
	self endon( "death" );

	self.montecalo_is_kart_boss = true;
	self.montecalo_kart_dying = false;
	self.no_gib = 1;
	self.no_powerups = true;
	self.ignore_nuke = true;
	self.b_ignore_cleanup = true;
	self.health = KART_HEALTH_BUFFER;
	self.maxhealth = KART_HEALTH_BUFFER;
	self.montecalo_kart_hp = get_kart_boss_health();
	if ( self.montecalo_kart_reinforced )
	{
		self.montecalo_kart_hp = Int( self.montecalo_kart_hp * KART_EEGG_HEALTH_MULT );
	}
	self.montecalo_kart_hp_max = self.montecalo_kart_hp;

	if ( KART_HIDE_BRAIN )
	{
		self Hide();
	}

	level.montecalo_kart_bosses[ level.montecalo_kart_bosses.size ] = self;

	// Esperar a que termine la logica de spawn ("risen"). Si la logica base
	// eligio otro punto, lo devolvemos al nuestro.
	self util::waittill_any_timeout( 3, "risen" );
	if ( Distance( self.origin, s_spot.origin ) > 64 )
	{
		self ForceTeleport( s_spot.origin, s_spot.angles );
	}
	if ( KART_HIDE_BRAIN )
	{
		self Hide();
	}

	// zombie_spawn_init puede haber reescrito la vida durante el spawn
	self.health = KART_HEALTH_BUFFER;
	self.maxhealth = KART_HEALTH_BUFFER;

	// Despues del spawn: _zm_spawner asigna la version de los zombis normales
	self.thundergun_fling_func = &kart_thundergun_near;
	self.thundergun_knockdown_func = &kart_thundergun_far;

	self zombie_utility::set_zombie_run_cycle_override_value( "sprint" );
	self ASMSetAnimationRate( get_kart_boss_anim_rate() );

	self attach_kart_visuals();
	if ( self.montecalo_kart_reinforced )
	{
		self.e_kart SetScale( KART_EEGG_SCALE );
		self.e_pilot SetScale( KART_EEGG_SCALE );
	}

	util::wait_network_frame();
	self start_kart_fx();
	self thread start_kart_engine_sound();

	self thread kart_drive_think();
	self thread kart_ram_think();
	self thread kart_follow_players();
	self thread kart_boss_death_think();

	level notify( "montecalo_kart_boss_spawned", self );
}

function private get_kart_boss_health()
{
	n_zombie_health = 150;
	if ( isdefined( level.zombie_health ) )
	{
		n_zombie_health = level.zombie_health;
	}

	n_health = ( n_zombie_health * KART_HEALTH_ZOMBIE_MULT ) + KART_HEALTH_BASE;

	n_players = GetPlayers().size;
	if ( n_players > 1 )
	{
		n_health = n_health * ( 1 + ( KART_HEALTH_PER_PLAYER * ( n_players - 1 ) ) );
	}

	return Int( n_health );
}

function private get_kart_boss_anim_rate()
{
	n_rate = KART_ANIM_RATE_BASE;
	if ( isdefined( level.round_number ) && level.round_number > KART_FIRST_ROUND_FALLBACK )
	{
		n_extra = level.round_number - KART_FIRST_ROUND_FALLBACK;
		n_rate = KART_ANIM_RATE_BASE + ( n_extra * KART_ANIM_RATE_PER_ROUND );
		if ( n_rate > KART_ANIM_RATE_MAX )
		{
			n_rate = KART_ANIM_RATE_MAX;
		}
	}
	return n_rate;
}

function private attach_kart_visuals()
{
	// Kart
	self.e_kart = Spawn( "script_model", self.origin );
	self.e_kart SetModel( KART_MODEL );
	self.e_kart.angles = self.angles;
	if ( !KART_SOLID )
	{
		self.e_kart NotSolid();
	}
	self.e_kart LinkTo( self, "tag_origin", KART_OFFSET, ( 0, 0, 0 ) );

	self.e_kart UseAnimTree( #animtree );

	// Piloto sentado (mismo espacio que el kart)
	self.e_pilot = Spawn( "script_model", self.origin );
	self.e_pilot SetModel( KART_PILOT_MODEL );
	self.e_pilot.angles = self.angles;
	self.e_pilot NotSolid();
	self.e_pilot LinkTo( self, "tag_origin", KART_OFFSET, ( 0, 0, 0 ) );
	self.e_pilot UseAnimTree( #animtree );

	// Anclaje del escape para los FX
	self.e_exhaust = Spawn( "script_model", self.origin );
	self.e_exhaust SetModel( "tag_origin" );
	self.e_exhaust LinkTo( self, "tag_origin", KART_EXHAUST_OFFSET, ( 0, 180, 0 ) );
}

function private start_kart_fx()
{
	if ( !isdefined( self.e_exhaust ) )
	{
		return;
	}

	if ( isdefined( level._effect[ "kart_engine_smoke" ] ) )
	{
		PlayFXOnTag( level._effect[ "kart_engine_smoke" ], self.e_exhaust, "tag_origin" );
	}
	if ( isdefined( level._effect[ "kart_engine_fire" ] ) )
	{
		PlayFXOnTag( level._effect[ "kart_engine_fire" ], self.e_exhaust, "tag_origin" );
	}
	if ( isdefined( level._effect[ "kart_engine_embers" ] ) )
	{
		PlayFXOnTag( level._effect[ "kart_engine_embers" ], self.e_exhaust, "tag_origin" );
	}
}

// Arranque y despues el motor en bucle, pegado al kart (se mueve con el)
function private start_kart_engine_sound()
{
	self endon( "death" );

	if ( !isdefined( self.e_kart ) )
	{
		return;
	}

	if ( KART_SND_ENGINE_START != "" )
	{
		self.e_kart PlaySound( KART_SND_ENGINE_START );
		wait( 1.2 );
	}

	if ( KART_SND_ENGINE_LOOP != "" && isdefined( self.e_kart ) )
	{
		self.e_kart PlayLoopSound( KART_SND_ENGINE_LOOP, 0.5 );
	}
}

//*****************************************************************************
// ANIMACION EN MARCHA
//*****************************************************************************

// Elige recta o curva segun los grados por segundo que gira el cerebro y ajusta
// el ritmo a su velocidad. En .gsc solo valen SetAnim y SetAnimKnobRestart
// (SetAnimRestart es de cliente).
function private kart_drive_think()
{
	self endon( "death" );

	v_last = self.origin;
	n_last_yaw = self.angles[1];
	n_speed = 0;
	n_turn = 0;
	n_side = 0;          // 1 = curva a izquierdas, -1 = a derechas, 0 = recta
	n_kart_rate = 1;
	n_pilot_rate = 1;
	b_busy = false;      // el piloto esta con un golpe o un zarpazo

	self.montecalo_kart_busy_until = 0;
	self.montecalo_kart_next_pain = 0;
	self.montecalo_kart_next_attack = 0;

	// El cliente necesita un frame para conocer los modelos recien creados
	util::wait_network_frame();
	self play_drive_anims( n_side, n_kart_rate, n_pilot_rate, 0, true );

	while ( true )
	{
		wait( 0.1 );

		// Medias suavizadas: el cerebro corrige el rumbo a tirones
		n_speed = ( n_speed * 0.5 ) + ( ( Distance2D( self.origin, v_last ) / 0.1 ) * 0.5 );
		n_turn = ( n_turn * 0.5 ) + ( ( AngleClamp180( self.angles[1] - n_last_yaw ) / 0.1 ) * 0.5 );
		v_last = self.origin;
		n_last_yaw = self.angles[1];

		n_new_side = n_side;
		if ( n_turn > KART_ANIM_TURN_ON )
		{
			n_new_side = 1;
		}
		else if ( n_turn < ( 0 - KART_ANIM_TURN_ON ) )
		{
			n_new_side = -1;
		}
		else if ( Abs( n_turn ) < KART_ANIM_TURN_OFF )
		{
			n_new_side = 0;
		}

		n_rate = n_speed / KART_ANIM_SPEED;
		n_new_kart_rate = math::clamp( n_rate, KART_ANIM_WHEEL_MIN, KART_ANIM_WHEEL_MAX );
		n_new_pilot_rate = math::clamp( n_rate, KART_ANIM_PILOT_MIN, KART_ANIM_PILOT_MAX );

		self try_attack_anim();

		b_was_busy = b_busy;
		b_busy = ( GetTime() < self.montecalo_kart_busy_until );
		b_side_changed = ( n_new_side != n_side );
		b_rate_changed = ( Abs( n_new_kart_rate - n_kart_rate ) > 0.12 );

		if ( b_side_changed )
		{
			n_side = n_new_side;
			n_kart_rate = n_new_kart_rate;
			n_pilot_rate = n_new_pilot_rate;
			self play_drive_anims( n_side, n_kart_rate, n_pilot_rate, KART_ANIM_BLEND, !b_busy );
		}
		else
		{
			if ( b_rate_changed )
			{
				// Mismo gesto, otro ritmo: sin reiniciar para que no salte
				n_kart_rate = n_new_kart_rate;
				n_pilot_rate = n_new_pilot_rate;
				self.e_kart SetAnim( get_kart_drive_anim( n_side ), 1.0, 0.1, n_kart_rate );
				self.e_kart send_anim_rate( n_kart_rate );
				self.e_pilot send_anim_rate( n_pilot_rate );
				if ( !b_busy && !b_was_busy )
				{
					self.e_pilot SetAnim( get_pilot_drive_anim( n_side ), 1.0, 0.1, n_pilot_rate );
				}
			}

			if ( b_was_busy && !b_busy )
			{
				self.e_pilot SetAnimKnobRestart( get_pilot_drive_anim( n_side ), 1.0, 0.2, n_pilot_rate );
				self.e_pilot send_anim( 5 + get_side_index( n_side ) );
			}
		}
	}
}

function private play_drive_anims( n_side, n_kart_rate, n_pilot_rate, n_blend, b_pilot )
{
	self.e_kart send_anim_rate( n_kart_rate );
	self.e_pilot send_anim_rate( n_pilot_rate );
	self.e_kart SetAnimKnobRestart( get_kart_drive_anim( n_side ), 1.0, n_blend, n_kart_rate );
	self.e_kart send_anim( 1 + get_side_index( n_side ) );
	if ( b_pilot )
	{
		self.e_pilot SetAnimKnobRestart( get_pilot_drive_anim( n_side ), 1.0, n_blend, n_pilot_rate );
		self.e_pilot send_anim( 5 + get_side_index( n_side ) );
	}
}

// self = modelo del kart o del piloto. Numeros: get_anim_by_id del .csc
function private send_anim( n_id )
{
	self clientfield::set( "montecalo_kart_anim", n_id );
}

function private send_anim_rate( n_rate )
{
	self clientfield::set( "montecalo_kart_rate", Int( math::clamp( n_rate * KART_ANIM_RATE_STEPS, 1, 31 ) ) );
}

// 0 = recta, 1 = curva a izquierdas, 2 = a derechas
function private get_side_index( n_side )
{
	if ( n_side > 0 )
	{
		return 1;
	}
	if ( n_side < 0 )
	{
		return 2;
	}
	return 0;
}

function private get_kart_drive_anim( n_side )
{
	if ( n_side > 0 )
	{
		return %mc_xa_kart_drive_l;
	}
	if ( n_side < 0 )
	{
		return %mc_xa_kart_drive_r;
	}
	return %mc_xa_kart_drive;
}

function private get_pilot_drive_anim( n_side )
{
	if ( n_side > 0 )
	{
		return %mc_xa_kart_pilot_drive_l;
	}
	if ( n_side < 0 )
	{
		return %mc_xa_kart_pilot_drive_r;
	}
	return %mc_xa_kart_pilot_drive;
}

// Golpe o zarpazo: kart_drive_think devuelve al piloto al volante al terminar
function private play_pilot_oneshot( anim_oneshot, n_id )
{
	self.montecalo_kart_busy_until = GetTime() + Int( ( GetAnimLength( anim_oneshot ) - 0.15 ) * 1000 );
	self.e_pilot SetAnimKnobRestart( anim_oneshot, 1.0, 0.1, 1.0 );
	self.e_pilot send_anim( n_id );
}

// Zarpazo cuando hay un jugador delante y cerca. Es solo visual: el dano lo
// ponen el atropello (kart_ram_think) y el golpe normal del cerebro.
function private try_attack_anim()
{
	if ( GetTime() < self.montecalo_kart_next_attack || GetTime() < self.montecalo_kart_busy_until )
	{
		return;
	}

	v_fwd = AnglesToForward( ( 0, self.angles[1], 0 ) );
	foreach ( e_player in GetPlayers() )
	{
		if ( !IsAlive( e_player ) || e_player laststand::player_is_in_laststand() )
		{
			continue;
		}
		if ( Distance( e_player.origin, self.origin ) > KART_ATTACK_RANGE )
		{
			continue;
		}

		v_to = e_player.origin - self.origin;
		if ( VectorDot( VectorNormalize( ( v_to[0], v_to[1], 0 ) ), v_fwd ) < 0.5 )
		{
			continue;
		}

		self.montecalo_kart_next_attack = GetTime() + KART_ATTACK_COOLDOWN_MS;
		self play_pilot_oneshot( %mc_xa_kart_pilot_attack, 9 );
		return;
	}
}

// Llamado desde el callback de dano: con armas automaticas entra muchas veces
// por segundo, por eso el margen. No corta un zarpazo a medias.
function private try_pain_anim()
{
	if ( !isdefined( self.montecalo_kart_next_pain ) || !isdefined( self.e_pilot ) )
	{
		return;
	}
	if ( GetTime() < self.montecalo_kart_next_pain || GetTime() < self.montecalo_kart_busy_until )
	{
		return;
	}

	self.montecalo_kart_next_pain = GetTime() + KART_PAIN_COOLDOWN_MS;
	self play_pilot_oneshot( %mc_xa_kart_pilot_pain, 8 );
}

//*****************************************************************************
// ATROPELLO
//*****************************************************************************

function private kart_ram_think()
{
	self endon( "death" );

	v_last = self.origin;

	while ( true )
	{
		wait( 0.1 );

		n_speed = Distance2D( self.origin, v_last ) / 0.1;
		v_last = self.origin;

		if ( n_speed < KART_RAM_MIN_SPEED )
		{
			continue;
		}

		v_fwd = AnglesToForward( ( 0, self.angles[1], 0 ) );

		foreach ( e_player in GetPlayers() )
		{
			if ( !IsAlive( e_player ) || e_player.sessionstate != "playing" )
			{
				continue;
			}
			if ( e_player laststand::player_is_in_laststand() )
			{
				continue;
			}
			if ( isdefined( e_player.montecalo_bus_seat ) )
			{
				continue;	// sentado en el autobus
			}
			if ( isdefined( e_player.montecalo_kart_ram_time ) && GetTime() < e_player.montecalo_kart_ram_time )
			{
				continue;
			}

			v_to = e_player.origin - self.origin;
			if ( Abs( v_to[2] ) > KART_RAM_HEIGHT )
			{
				continue;
			}
			if ( Distance2D( e_player.origin, self.origin ) > KART_RAM_RADIUS )
			{
				continue;
			}

			v_to_flat = VectorNormalize( ( v_to[0], v_to[1], 0 ) );
			if ( VectorDot( v_to_flat, v_fwd ) < 0.3 )
			{
				continue;
			}

			e_player.montecalo_kart_ram_time = GetTime() + KART_RAM_COOLDOWN_MS;
			e_player DoDamage( KART_RAM_DAMAGE, self.origin, self );
			e_player SetVelocity( ( v_fwd * KART_RAM_PUSH ) + ( 0, 0, 160 ) );
			Earthquake( 0.4, 0.5, e_player.origin, 200 );
		}
	}
}

//*****************************************************************************
// DANO Y MUERTE
//*****************************************************************************

// Registrado con zm::register_actor_damage_callback. Devuelve -1 para los
// actores que no son el kart (no tocamos su dano).
function kart_boss_damage_callback( inflictor, attacker, damage, flags, meansofdeath, weapon, vpoint, vdir, sHitLoc, psOffsetTime, boneIndex, surfaceType )
{
	if ( !IS_TRUE( self.montecalo_is_kart_boss ) )
	{
		return -1;
	}

	if ( IS_TRUE( self.montecalo_kart_dying ) )
	{
		return damage;
	}

	if ( IS_TRUE( self.montecalo_kart_reinforced ) && ( !isdefined( attacker ) || !IsPlayer( attacker ) ) )
	{
		self.health = KART_HEALTH_BUFFER;
		return 0;
	}

	self.montecalo_kart_hp = self.montecalo_kart_hp - damage;

	if ( self.montecalo_kart_hp <= 0 )
	{
		self.montecalo_kart_dying = true;
		self.montecalo_kart_killer = attacker;
		if ( IS_TRUE( self.montecalo_kart_reinforced ) )
		{
			level.montecalo_kart_reinforced_killed = true;
		}
		return self.health + 1;
	}

	// Insta-Kill / Nuke ponen health = 1 antes de hacer dano: lo reponemos
	self.health = KART_HEALTH_BUFFER;
	self try_pain_anim();
	return 0;
}

// Llamadas por _zm_weap_thundergun (self = cerebro del kart). El dano pasa por
// kart_boss_damage_callback como cualquier otro.
function private kart_thundergun_near( e_player )
{
	self DoDamage( Int( self.montecalo_kart_hp_max * KART_THUNDERGUN_NEAR ), e_player.origin, e_player );
}

function private kart_thundergun_far( e_player, b_gib )
{
	self DoDamage( Int( self.montecalo_kart_hp_max * KART_THUNDERGUN_FAR ), e_player.origin, e_player );
}

function private kart_boss_death_think()
{
	self waittill( "death", e_attacker );

	v_origin = self.origin;
	v_angles = self.angles;
	e_kart = self.e_kart;
	e_pilot = self.e_pilot;
	e_exhaust = self.e_exhaust;

	ArrayRemoveValue( level.montecalo_kart_bosses, self );

	if ( isdefined( e_exhaust ) )
	{
		e_exhaust Delete();
	}

	// El kart salta, pierde una rueda y se queda ardiendo donde ha caido
	if ( isdefined( e_kart ) )
	{
		e_kart StopLoopSound( 0.3 );
		if ( KART_SND_ENGINE_DEATH != "" )
		{
			e_kart PlaySound( KART_SND_ENGINE_DEATH );
		}
		e_kart Unlink();
		e_kart.origin = v_origin;
		e_kart.angles = ( 0, v_angles[1], 0 );
		e_kart SetAnimKnobRestart( %mc_xa_kart_death, 1.0, 0.05, 1.0 );
		e_kart send_anim( 4 );
		e_kart thread kart_wreck_burn();
	}

	// El piloto sale despedido o, si no hay sitio, se desploma en el kart
	if ( isdefined( e_pilot ) )
	{
		e_pilot Unlink();
		e_pilot thread pilot_death( v_origin, v_angles[1] );
	}

	Earthquake( 0.45, 0.6, v_origin, 700 );

	foreach ( e_player in GetPlayers() )
	{
		if ( IsAlive( e_player ) && !e_player laststand::player_is_in_laststand() )
		{
			e_player zm_score::add_to_player_score( KART_KILL_POINTS );
		}
	}

	level thread zm_powerups::specific_powerup_drop( "full_ammo", v_origin + ( 0, 0, 40 ) );

	IPrintLnBold( "El Piloto ha quedado fuera de carrera" );

	level notify( "montecalo_kart_boss_killed", v_origin, e_attacker );
}

// self = modelo del piloto, ya suelto. Las dos animaciones arrancan desde el
// asiento, asi que el modelo no se mueve: el vuelo va dentro de la animacion.
function private pilot_death( v_origin, n_yaw )
{
	self.origin = v_origin;

	s_eject = get_eject_landing( v_origin, n_yaw );
	if ( isdefined( s_eject ) )
	{
		self.angles = ( 0, s_eject.yaw, 0 );
		self SetAnimKnobRestart( %mc_xa_kart_pilot_eject, 1.0, 0.05, 1.0 );
		self send_anim( 10 );
		// Compensa el desnivel entre el kart y el punto de caida
		self MoveTo( ( v_origin[0], v_origin[1], v_origin[2] + s_eject.drop ), 1.0 );
	}
	else
	{
		self.angles = ( 0, n_yaw, 0 );
		self SetAnimKnobRestart( %mc_xa_kart_pilot_slump, 1.0, 0.05, 1.0 );
		self send_anim( 11 );
	}

	wait( KART_WRECK_TIME );
	self sink_and_delete();
}

// Busca hacia donde puede salir despedido el piloto (recto o 35 grados a un
// lado) sin atravesar vallas ni caer por un desnivel. undefined = no hay sitio.
function private get_eject_landing( v_origin, n_yaw )
{
	a_offsets = [];
	a_offsets[ 0 ] = 0;
	a_offsets[ 1 ] = 35;
	a_offsets[ 2 ] = -35;

	foreach ( n_offset in a_offsets )
	{
		v_dir = AnglesToForward( ( 0, n_yaw + n_offset, 0 ) );
		v_path = v_dir * ( KART_EJECT_DIST + KART_EJECT_MARGIN );

		if ( !is_path_clear( v_origin + ( 0, 0, 24 ), v_path ) || !is_path_clear( v_origin + ( 0, 0, 60 ), v_path ) )
		{
			continue;
		}

		v_land = v_origin + ( v_dir * KART_EJECT_DIST );
		a_trace = BulletTrace( v_land + ( 0, 0, 60 ), v_land - ( 0, 0, 60 ), false, undefined );
		if ( a_trace[ "fraction" ] >= 1 )
		{
			continue;
		}

		n_drop = a_trace[ "position" ][2] - v_origin[2];
		if ( Abs( n_drop ) > 30 )
		{
			continue;
		}

		s_eject = SpawnStruct();
		s_eject.yaw = n_yaw + n_offset;
		s_eject.drop = n_drop;
		return s_eject;
	}

	return undefined;
}

function private is_path_clear( v_start, v_path )
{
	a_trace = BulletTrace( v_start, v_start + v_path, false, undefined );
	return ( a_trace[ "fraction" ] >= 1 );
}

function private kart_wreck_burn()
{
	e_blast = Spawn( "script_model", self.origin + ( 0, 0, 12 ) );
	e_blast SetModel( "tag_origin" );
	e_fx = Spawn( "script_model", self.origin + ( 0, 0, 20 ) );
	e_fx SetModel( "tag_origin" );

	util::wait_network_frame();

	// Fogonazo: fuego grande de vehiculo durante el salto del kart
	PlayFXOnTag( "fire/fx_fire_vehicle_sector", e_blast, "tag_origin" );

	if ( isdefined( level._effect[ "kart_engine_fire" ] ) )
	{
		PlayFXOnTag( level._effect[ "kart_engine_fire" ], e_fx, "tag_origin" );
	}
	if ( isdefined( level._effect[ "kart_engine_smoke" ] ) )
	{
		PlayFXOnTag( level._effect[ "kart_engine_smoke" ], e_fx, "tag_origin" );
	}

	wait( 1.8 );
	e_blast Delete();

	wait( KART_WRECK_TIME - 1.8 );
	e_fx Delete();
	self sink_and_delete();
}

// Los restos se hunden en el suelo en vez de desaparecer de golpe
function private sink_and_delete()
{
	self MoveZ( -45, 2.5 );
	wait( 2.6 );
	self Delete();
}

//*****************************************************************************
// COMANDOS DE DESARROLLO (solo developer 1/2)
//
//   /set montecalo_dev_kart 1   -> saca un kart ya mismo (sin esperar ronda)
//*****************************************************************************

/#
function private dev_commands_think()
{
	SetDvar( "montecalo_dev_kart", "0" );

	level flag::wait_till( "initial_blackscreen_passed" );

	while ( true )
	{
		if ( GetDvarInt( "montecalo_dev_kart" ) > 0 )
		{
			SetDvar( "montecalo_dev_kart", "0" );
			spawn_kart_boss();
		}
		wait( 0.5 );
	}
}
#/
