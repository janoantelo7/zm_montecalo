#using scripts\shared\array_shared;
#using scripts\shared\flag_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_audio;

#insert scripts\shared\shared.gsh;

#precache( "model", "mc_env_farola_on" );
#precache( "model", "mc_env_farola_calle_on" );
#precache( "model", "mc_env_foco_led_on" );
#precache( "model", "mc_env_foco_puente_on" );
#precache( "model", "mc_env_foco_obra_on" );
#precache( "model", "mc_bldg_cartel_bar_on" );

#namespace zm_montecalo_power;

#define POWER_LAMP_TN          "mc_power_lamp"        // farolas y focos apagados hasta dar la luz
#define POWER_MUSIC_DELAY      4                      // segundos entre el interruptor y la musica

//*****************************************************************************
// POWER - Eventos tras activar la electricidad (power_on)
//*****************************************************************************

function init()
{
	level thread init_bridge_gate_hints();
	level thread watch_power_events();
	level thread watch_bridge_gate();
	level thread watch_power_lights();
}

function private watch_power_events()
{
	level flag::wait_till( "power_on" );

	// Activar rotacion de focos en las torres de vigilancia
	a_spotlights = GetEntArray( "watchtower_spotlight", "targetname" );
	if ( isdefined( a_spotlights ) && a_spotlights.size > 0 )
	{
		foreach ( e_light in a_spotlights )
		{
			e_light thread spotlight_sweep_think();
		}
	}
}

// Estados de luz (ver worldspawn y docs/ESTADO_MAPA_RADIANT.md):
//   estado 2 = set_lighting_state( 1 ): sin electricidad, lo pone zm_usermap.gsc
//   estado 1 = set_lighting_state( 0 ): con electricidad
// Las luces con lightingstate1 "1" y lightingstate2 "0" se encienden aqui: todas las
// farolas y focos menos el Bar. Bidones, hogueras y karts arden siempre.
function private watch_power_lights()
{
	level flag::wait_till( "power_on" );

	foreach ( e_player in GetPlayers() )
	{
		e_player PlayLocalSound( "mc_power_on" );
	}
	wait( 0.6 );

	level util::set_lighting_state( 0 );
	foreach ( e_lamp in GetEntArray( POWER_LAMP_TN, "targetname" ) )
	{
		e_lamp SetModel( lamp_on_model( e_lamp.model ) );
	}

	wait( POWER_MUSIC_DELAY );
	level thread zm_audio::sndMusicSystem_PlayState( "power_on" );
}

// Modelo encendido de cada luminaria (los coloca apagados tools/fase2/gen_lighting.py)
function private lamp_on_model( str_off )
{
	switch ( str_off )
	{
		case "mc_env_farola_calle_off":
			return "mc_env_farola_calle_on";
		case "mc_env_foco_led_off":
			return "mc_env_foco_led_on";
		case "mc_env_foco_puente_off":
			return "mc_env_foco_puente_on";
		case "mc_env_foco_obra_off":
			return "mc_env_foco_obra_on";
		case "mc_bldg_cartel_bar":
			return "mc_bldg_cartel_bar_on";
	}
	return "mc_env_farola_on";
}

function private spotlight_sweep_think()
{
	self endon( "death" );

	// Barrido centrado en la orientacion que tiene el foco en Radiant:
	// primero gira a un lado la mitad del arco y despues va y viene entre
	// -45 y +45 grados (90 grados de arco en total).
	n_sweep_angle = 90;
	n_sweep_time = 3.5;

	self RotateYaw( n_sweep_angle * -0.5, n_sweep_time * 0.5, 0.3, 0.3 );
	self waittill( "rotatedone" );

	while ( true )
	{
		self RotateYaw( n_sweep_angle, n_sweep_time, 0.6, 0.6 );
		self waittill( "rotatedone" );

		self RotateYaw( n_sweep_angle * -1, n_sweep_time, 0.6, 0.6 );
		self waittill( "rotatedone" );
	}
}

function private watch_pap_gate()
{
	// La compuerta del Pack-a-Punch se abre al activar la electricidad (estilo clasico)
	level flag::wait_till( "power_on" );

	a_gates = GetEntArray( "pap_gate", "targetname" );
	if ( !isdefined( a_gates ) || a_gates.size == 0 )
	{
		return;
	}

	foreach ( e_gate in a_gates )
	{
		e_gate thread open_pap_gate();
	}

	// Un solo sonido para toda la compuerta (antes sonaba una vez por pieza)
	PlaySoundAtPosition( "mc_gate_open", a_gates[0].origin );
	IPrintLnBold( "Compuerta del Pack-a-Punch abierta!" );
}

function private open_pap_gate()
{
	v_move = ( 0, 0, 128 );
	if ( isdefined( self.script_vector ) )
	{
		v_move = self.script_vector;
	}
	n_time = 2.5;

	self MoveTo( self.origin + v_move, n_time, 0.5, 0.5 );
	self waittill( "movedone" );

	// Solo el clip (script_brushmodel con DYNAMICPATH) corta el NavMesh;
	// las barreras visuales (script_model) se mueven sin mas.
	if ( self.classname == "script_brushmodel" )
	{
		self ConnectPaths();
	}
}

function private init_bridge_gate_hints()
{
	a_hints = GetEntArray( "bridge_power_hint", "targetname" );
	if ( !isdefined( a_hints ) || a_hints.size == 0 )
	{
		return;
	}

	foreach ( e_hint in a_hints )
	{
		e_hint SetCursorHint( "HINT_NOICON" );
		e_hint SetHintString( "Activa la electricidad para abrir el puente" );
	}
}

function private watch_bridge_gate()
{
	// El puente peatonal permanece cerrado en ambos extremos hasta activar la electricidad.
	level flag::wait_till( "power_on" );

	if ( level flag::exists( "enter_paddock_from_bridge" ) )
	{
		level flag::set( "enter_paddock_from_bridge" );
	}

	a_hints = GetEntArray( "bridge_power_hint", "targetname" );
	if ( isdefined( a_hints ) )
	{
		foreach ( e_hint in a_hints )
		{
			e_hint Delete();
		}
	}

	a_gates = GetEntArray( "bridge_power_gate", "targetname" );
	if ( !isdefined( a_gates ) || a_gates.size == 0 )
	{
		return;
	}

	foreach ( e_gate in a_gates )
	{
		// Una vez por extremo: la hoja visible, no su clip
		if ( e_gate.classname == "script_model" )
		{
			PlaySoundAtPosition( "mc_gate_open", e_gate.origin );
		}
		e_gate thread open_pap_gate();
	}

	wait( 2.8 );
	IPrintLnBold( "Puente desbloqueado!" );
}
