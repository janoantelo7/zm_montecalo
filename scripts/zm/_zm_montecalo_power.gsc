#using scripts\shared\array_shared;
#using scripts\shared\flag_shared;
#using scripts\shared\util_shared;

#insert scripts\shared\shared.gsh;

#namespace zm_montecalo_power;

//*****************************************************************************
// POWER - Eventos tras activar la electricidad (power_on)
//*****************************************************************************

function init()
{
	if ( !level flag::exists( "pap_unlocked" ) )
	{
		level flag::init( "pap_unlocked" );
	}

	level thread watch_power_events();
	level thread watch_pap_gate();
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
	// La compuerta del Pack-a-Punch requiere electricidad y todos los cristales destruidos
	level flag::wait_till_all( array( "power_on", "pap_unlocked" ) );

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
	PlaySoundAtPosition( "zmb_perks_packa_ready", a_gates[0].origin );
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
