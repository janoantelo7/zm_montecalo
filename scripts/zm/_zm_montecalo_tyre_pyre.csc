#using scripts\codescripts\struct;
#using scripts\shared\system_shared;
#using scripts\shared\util_shared;

#insert scripts\shared\shared.gsh;
#insert scripts\shared\version.gsh;

#precache( "client_fx", "fire/fx_fire_window_100x100" );
#precache( "client_fx", "fire/fx_fire_barrel_30x30" );
#precache( "client_fx", "fire/fx_fire_ground_rubble_50x50" );
#precache( "client_fx", "fire/fx_fire_embers_rubble_10x10" );
#precache( "client_fx", "fire/fx_fire_embers_150x150" );
#precache( "client_fx", "smoke/fx_smk_window_100x100_black" );
#precache( "client_fx", "smoke/fx_smk_barrel_30x30" );
#precache( "client_fx", "light/fx_light_barrel_fire_factory_zmb" );

#namespace zm_montecalo_tyre_pyre;

//*****************************************************************************
// GRAN HOGUERA DE NEUMATICOS (Paddock) - fuego, humo y resplandor
//
// Solo cliente: cada jugador lanza los FX en su PC y no se gasta ninguna entidad
// de servidor. Lee los script_struct "montecalo_pyre_fx" que coloca
// tools/entorno/place_tyre_pyre.py; script_string = clave de pyre_fx.
//*****************************************************************************

function autoexec __init__sytem__()
{
	system::register( "zm_montecalo_tyre_pyre", &__init__, &__main__, undefined );
}

function __init__()
{
	level._effect[ "pyre_flame_lg" ]    = "fire/fx_fire_window_100x100";
	level._effect[ "pyre_flame_md" ]    = "fire/fx_fire_barrel_30x30";
	level._effect[ "pyre_flame_base" ]  = "fire/fx_fire_ground_rubble_50x50";
	level._effect[ "pyre_embers_core" ] = "fire/fx_fire_embers_rubble_10x10";
	level._effect[ "pyre_embers_air" ]  = "fire/fx_fire_embers_150x150";
	level._effect[ "pyre_smoke_col" ]   = "smoke/fx_smk_window_100x100_black";
	level._effect[ "pyre_smoke_puff" ]  = "smoke/fx_smk_barrel_30x30";
	level._effect[ "pyre_glow" ]        = "light/fx_light_barrel_fire_factory_zmb";
}

function __main__()
{
	level thread light_pyre();
}

function private light_pyre()
{
	util::waitforclient( 0 );
	wait( 1 );

	a_structs = struct::get_array( "montecalo_pyre_fx", "targetname" );
	if ( !isdefined( a_structs ) )
	{
		return;
	}

	foreach ( s_fx in a_structs )
	{
		if ( !isdefined( s_fx.script_string ) || !isdefined( level._effect[ s_fx.script_string ] ) )
		{
			continue;
		}

		v_angles = ( 0, 0, 0 );
		if ( isdefined( s_fx.angles ) )
		{
			v_angles = s_fx.angles;
		}

		for ( i = 0; i < GetLocalPlayers().size; i++ )
		{
			PlayFX( i, level._effect[ s_fx.script_string ], s_fx.origin, AnglesToForward( v_angles ), AnglesToUp( v_angles ) );
		}
	}
}
