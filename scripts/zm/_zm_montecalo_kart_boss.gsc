#using scripts\codescripts\struct;
#using scripts\shared\array_shared;
#using scripts\shared\flag_shared;
#using scripts\shared\laststand_shared;
#using scripts\shared\util_shared;
#using scripts\shared\ai\zombie_utility;
#using scripts\zm\_zm;
#using scripts\zm\_zm_powerups;
#using scripts\zm\_zm_score;
#using scripts\zm\_zm_zonemgr;

#insert scripts\shared\shared.gsh;

#using_animtree( "generic" );

#precache( "model", "mc_prop_kart_destroyed" );
#precache( "model", "c_zom_der_zombie_head1" );
#precache( "model", "tag_origin" );
#precache( "fx", "smoke/fx_smk_line_25_black" );
#precache( "fx", "fire/fx_fire_barrel_30x30" );
#precache( "fx", "fire/fx_fire_barrel_embers_30x30" );

#namespace zm_montecalo_kart_boss;

//*****************************************************************************
// MINI-JEFE "EL PILOTO" - zombi en kart (PROTOTIPO)
//
// Idea: un zombi piloto con casco y mono que persigue a los jugadores montado
// en un kart oxidado que echa humo y fuego por el escape.
//
// Como funciona (truco habitual en mods de BO3, sin vehiculo real):
//   1. "Cerebro": un zombi normal sacado de level.zombie_spawners, oculto
//      (Hide) y en sprint acelerado. Usa el NavMesh como cualquier zombi, asi
//      que persigue bien, cruza puertas abiertas y no se atasca como un
//      vehiculo con IA. Sus hitboxes siguen recibiendo los disparos.
//   2. Kart: script_model "mc_prop_kart_destroyed" (el mismo del Paddock)
//      enganchado con LinkTo al tag_origin del cerebro. El morro (+X del
//      modelo) mira hacia donde corre el zombi.
//   3. Piloto: script_model con el mismo cuerpo y accesorios del zombi cerebro
//      (cabeza/gorro copiados con GetAttach*, con respaldo a c_zom_der_zombie_head1),
//      hundido en el asiento (las piernas quedan bajo el suelo, ocultas por
//      el kart) y con la animacion nativa "ai_zombie_base_boardtear_aligned_m_1_hold"
//      (brazos al frente = agarrando el volante). En BO3 no existe ninguna
//      animacion nativa de ir sentado; cuando haya una propia (xanim) o un
//      modelo de piloto posado, basta con cambiar los #define de abajo.
//   4. FX: humo negro siempre y fuego + brasas en el escape (los mismos FX
//      de los karts destruidos, _zm_montecalo_fx.gsc).
//   5. Sonido: arranque + motor en bucle sobre el kart y petardazo al morir
//      (alias propios; BO3 no trae ningun motor de coche cargado en Zombies).
//
// Cuando aparece: la primera vez en la ronda 12 (gancho de
// _zm_montecalo_rounds.gsc) y despues cada 5-7 rondas. Nunca en ronda de
// perros (se aplaza a la siguiente). Sale a mitad de ronda, junto a los
// zombis normales, y la ronda no termina hasta que muere (como el Panzer).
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
#define KART_ANIM_RATE_BASE        1.02   // Velocidad sprint hasta ronda 12 (esquivable)
#define KART_ANIM_RATE_PER_ROUND   0.005  // Escalado suave desde la ronda 12
#define KART_ANIM_RATE_MAX         1.10   // Tope en rondas altas (ronda 28+)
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
#define KART_MODEL                 "mc_prop_kart_destroyed"
#define KART_PILOT_HEAD_FALLBACK   "c_zom_der_zombie_head1"
#define KART_OFFSET                ( 0, 0, 0 )
#define KART_PILOT_OFFSET          ( -8, 0, -26 ) // Asiento: hunde las piernas
#define KART_PILOT_ANIM            %ai_zombie_base_boardtear_aligned_m_1_hold
#define KART_EXHAUST_OFFSET        ( -34, -10, 18 )
#define KART_HIDE_BRAIN            1      // 0 = ver el zombi cerebro (depurar)
#define KART_SOLID                 0      // 1 = el kart bloquea al jugador

// Sonido del motor (alias de sound/aliases/zm_montecalo_aliases.csv; WAV
// generados por tools/sonido/gen_kart_engine.py). "" = sin sonido.
#define KART_SND_ENGINE_LOOP       "mc_kart_boss_engine_loop"
#define KART_SND_ENGINE_START      "mc_kart_boss_engine_start"
#define KART_SND_ENGINE_DEATH      "mc_kart_boss_engine_death"

// Structs opcionales de Radiant (los mismos que el gancho de rounds)
#define KART_SPAWN_TARGETNAME      "montecalo_miniboss_spawn"
#define KART_SPAWN_MIN_DIST        400    // No salir encima de un jugador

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

// Prioridad: structs de Radiant en zona activa > dog_location > riser
function private get_kart_spawn_origin()
{
	a_candidates = [];

	a_structs = struct::get_array( KART_SPAWN_TARGETNAME, "targetname" );
	foreach ( s in a_structs )
	{
		str_zone = zm_zonemgr::get_zone_from_position( s.origin + ( 0, 0, 32 ), false );
		if ( isdefined( str_zone ) )
		{
			a_candidates[ a_candidates.size ] = s.origin;
		}
	}

	if ( a_candidates.size == 0 && isdefined( level.zm_loc_types[ "dog_location" ] ) )
	{
		foreach ( s in level.zm_loc_types[ "dog_location" ] )
		{
			a_candidates[ a_candidates.size ] = s.origin;
		}
	}

	if ( a_candidates.size == 0 && isdefined( level.zm_loc_types[ "zombie_location" ] ) )
	{
		foreach ( s in level.zm_loc_types[ "zombie_location" ] )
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
	a_players = GetPlayers();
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

	self thread kart_ram_think();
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

	// Piloto: mismo cuerpo y accesorios (cabeza/gorro) que el zombi cerebro
	self.e_pilot = Spawn( "script_model", self.origin );
	self.e_pilot SetModel( self.model );

	n_attached = 0;
	n_attach = self GetAttachSize();
	for ( i = 0; i < n_attach; i++ )
	{
		str_att_model = self GetAttachModelName( i );
		str_att_tag = self GetAttachTagName( i );
		if ( isdefined( str_att_model ) && str_att_model != "" )
		{
			if ( isdefined( str_att_tag ) && str_att_tag != "" )
			{
				self.e_pilot Attach( str_att_model, str_att_tag );
			}
			else
			{
				self.e_pilot Attach( str_att_model );
			}
			n_attached++;
		}
	}

	if ( n_attached == 0 )
	{
		if ( isdefined( self.headmodel ) && self.headmodel != "" )
		{
			self.e_pilot Attach( self.headmodel );
			n_attached++;
		}
		if ( isdefined( self.hatmodel ) && self.hatmodel != "" )
		{
			self.e_pilot Attach( self.hatmodel );
		}
	}

	if ( n_attached == 0 )
	{
		self.e_pilot Attach( KART_PILOT_HEAD_FALLBACK );
	}

	self.e_pilot.angles = self.angles;
	self.e_pilot NotSolid();
	self.e_pilot LinkTo( self, "tag_origin", KART_PILOT_OFFSET, ( 0, 0, 0 ) );
	self.e_pilot UseAnimTree( #animtree );
	self.e_pilot thread pilot_anim_loop();

	// Anclaje del escape para los FX
	self.e_exhaust = Spawn( "script_model", self.origin );
	self.e_exhaust SetModel( "tag_origin" );
	self.e_exhaust LinkTo( self, "tag_origin", KART_EXHAUST_OFFSET, ( 0, 180, 0 ) );
}

// La animacion se relanza al terminar por si el xanim no esta marcado como loop
function private pilot_anim_loop()
{
	self endon( "death" );

	util::wait_network_frame();

	n_length = GetAnimLength( KART_PILOT_ANIM );
	if ( n_length < 0.5 )
	{
		n_length = 0.5;
	}

	while ( true )
	{
		self SetAnimKnobRestart( KART_PILOT_ANIM, 1.0, 0.1, 1.0 );
		wait( n_length - 0.05 );
	}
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

	if ( isdefined( e_pilot ) )
	{
		e_pilot Delete();
	}
	if ( isdefined( e_exhaust ) )
	{
		e_exhaust Delete();
	}

	// El kart se queda ardiendo unos segundos donde ha caido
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
		e_kart thread kart_wreck_burn();
	}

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

function private kart_wreck_burn()
{
	e_fx = Spawn( "script_model", self.origin + ( 0, 0, 20 ) );
	e_fx SetModel( "tag_origin" );

	util::wait_network_frame();

	if ( isdefined( level._effect[ "kart_engine_fire" ] ) )
	{
		PlayFXOnTag( level._effect[ "kart_engine_fire" ], e_fx, "tag_origin" );
	}
	if ( isdefined( level._effect[ "kart_engine_smoke" ] ) )
	{
		PlayFXOnTag( level._effect[ "kart_engine_smoke" ], e_fx, "tag_origin" );
	}

	wait( 12 );

	e_fx Delete();
	if ( isdefined( self ) )
	{
		self Delete();
	}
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
