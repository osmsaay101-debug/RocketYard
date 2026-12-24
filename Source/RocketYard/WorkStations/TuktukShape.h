// G-102: the measures of the tuktuk, the same for its model, its driving, its seats and its bed.
// Tools/Blender/build_tuktuk_g102.py builds the model to them (metres there, and y the other way round).
// cm, X = ahead, Y = right, Z = up; the origin is on the ground, in the middle between the wheels' sides
#pragma once

#include "CoreMinimal.h"

namespace TuktukShape
{
	constexpr double FrontX = 140.0, RearX = -150.0, HalfTrack = 66.0, WheelR = 28.0;
	constexpr double WheelBase = FrontX - RearX;
	/** Its whole length and half width */
	constexpr double Nose = 176.0, Tail = -264.0, HalfWide = 81.0;
	/** Edges of the roof; nothing of the roof hangs lower */
	constexpr double RoofFront = 112.0, RoofBack = -68.0, RoofLow = 204.0, RoofTop = 219.0;

	/** The fork with the front wheel turns about this line */
	inline const FVector HeadAt(130.0, 0.0, 66.0);
	inline const FVector HeadAxis = FVector(-0.25, 0.0, 1.0).GetSafeNormal();

	/** Where the soles stand: driver (front left), beside him, behind the driver, behind the passenger. The hips are about 26 behind it and 48 above;
	 * the cushion's top is 28 above the floor, the backrest 49 behind this point. Koca's head reaches 153 above the floor */
	constexpr double CabFloor = 46.0;
	inline const FVector SeatAt[4] = { FVector(58.0, -33.0, CabFloor), FVector(58.0, 33.0, CabFloor), FVector(-18.0, -33.0, CabFloor), FVector(-18.0, 33.0, CabFloor) };

	/** The steering wheel: its middle, the way it faces (to the driver's chest), the radius to the middle of the rim */
	inline const FVector HelmAt(83.0, -33.0, 124.0);
	inline const FVector HelmAxis = FVector(-0.79, 0.0, 0.61).GetSafeNormal();
	constexpr double HelmR = 17.0;
	/** The steering wheel turns so much for every degree of the front wheel: the hands never have to let go */
	constexpr double HelmRatio = 1.7;

	/** What the riders hold on to: the upright handle in front of seat 1, the bar behind the front seats (level, from side to side) */
	inline const FVector HandleAt(84.0, 68.0, 122.0);
	inline const FVector RailAt(-2.0, 0.0, 112.0);

	/** The bed, inside its boards. Its floor is flat all over: no wheel arches in it */
	constexpr double BedFront = -72.0, BedBack = -258.0, BedSide = 75.0, BedFloor = 72.0, BoardTop = 116.0;
	/** The tailgate's lower edge; closed it stands up to BoardTop, open it lies level with the floor behind the bed */
	inline const FVector HingeAt(-260.0, 0.0, BedFloor);
	/** The two chains that hold it: they hang down from the corner posts, and swing out to its ears (45 degrees) as it opens */
	inline const FVector ChainAt(-260.0, 0.0, 112.0);
	constexpr double ChainWide = 45.0;
	/** Behind this the bed begins, for whoever aims at it */
	constexpr double BedFrom = -69.0;
}
