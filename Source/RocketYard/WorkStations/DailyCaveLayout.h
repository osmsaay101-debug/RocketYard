// Rocket Yard - G-43: the plan of one day's cave. A seed and a few numbers always give the same cave, so the server only
// sends the seed and every machine digs the same tunnels. No engine objects in here: it can be worked out on any thread.
#pragma once

#include "CoreMinimal.h"

/** What the plan needs to know about the kind of day */
struct FDailyCaveOrder
{
	int32 Seed = 1;
	int32 RockCount = 115;
	int32 GasRooms = 2;
	int32 OldCarts = 0;
	/** Chance that a side corridor has old rails */
	float SideRailChance = 0.f;
	/** Distance between the timber frames of the main gallery */
	float TimberEveryCm = 700.f;
	/** Chance that a side corridor is timbered too */
	float SideTimberChance = 0.f;
	/** Loose stones in the ceiling, for a day that shakes */
	int32 LooseStones = 0;
	/** G-46: the station stands in a room of the map: only its shaft is cut into the rock */
	bool bStationInRoom = false;
};

/** One piece of a corridor: a straight line on the ground plan, with the floor's height at both ends */
struct FCaveSegment
{
	FVector2D A = FVector2D::ZeroVector;
	FVector2D B = FVector2D::ZeroVector;
	float ZA = 0.f;
	float ZB = 0.f;
	float HalfWidth = 130.f;
	float Height = 280.f;
};

struct FCaveCorridor
{
	/** Middle of the floor */
	TArray<FVector> Points;
	float HalfWidth = 130.f;
	float Height = 280.f;
	int32 From = 0;
	int32 To = 0;
	bool bMain = false;
	bool bNarrow = false;
	bool bRails = false;
	bool bTimber = false;
	bool bPlugged = false;
};

/** QuickGas: thin voice, quick body. HeavyGas: deep voice, slow body. */
enum class ECaveRoom : uint8 { Hall, Junction, Room, QuickGas, HeavyGas };

inline bool IsGasRoom(ECaveRoom Kind) { return Kind == ECaveRoom::QuickGas || Kind == ECaveRoom::HeavyGas; }

struct FCaveRoom
{
	FVector At = FVector::ZeroVector;
	float Radius = 200.f;
	float Height = 300.f;
	ECaveRoom Kind = ECaveRoom::Junction;
	int32 Column = 0;
	int32 Row = 0;
	int32 Links = 0;
	bool bMain = false;
};

/** A rock that can be broken. Size 0 = small, 1 = ordinary, 2 = big. */
struct FCaveRock
{
	FVector At = FVector::ZeroVector;
	float Yaw = 0.f;
	float Scale = 1.f;
	uint8 Size = 0;
	uint8 Variant = 0;
	/** Still in the ceiling at the start of the day; a tremor lets it fall */
	bool bLoose = false;
	float CeilingZ = 300.f;
};

struct FCaveCart
{
	FVector At = FVector::ZeroVector;
	FRotator Rotation = FRotator::ZeroRotator;
};

/** Things that only stand there */
enum class ECaveProp : uint8
{
	Rail, BrokenRail, Arch, Post, Beam, Lamp, BlueLamp, LanternPost, BlueLanternPost, Stalagmites, Pillar, Crates, Sacks, QuickVent, HeavyVent, Lever,
	Count
};

class FDailyCaveLayout
{
public:
	void Make(const FDailyCaveOrder& Order);

	bool bStationInRoom = false;
	TArray<FCaveRoom> Rooms; // 0 = the elevator's hall
	TArray<FCaveCorridor> Corridors;
	TArray<FCaveRock> Rocks; // the loose ones come last
	int32 NumFixedRocks = 0;
	/** Old carts that only stand there (the one that rolls is an actor of its own, ABrakeCart) */
	TArray<FCaveCart> Carts;
	TArray<FTransform> Props[static_cast<int32>(ECaveProp::Count)];
	enum class ELight : uint8 { Lantern, Blue, QuickVent, HeavyVent };
	struct FLight { FVector At; ELight Kind; };
	TArray<FLight> Lights;
	/** Middle of the main track: from the middle of the elevator (0, 0, 0), straight out of its door along +X, downhill to the far end */
	TArray<FVector> Track;
	float TrackLength = 0.f;

	/** Middle of the track after so many centimetres, and its direction */
	FVector OnTrack(float Along, FVector* OutDirection = nullptr) const;
	/** The track passes within so many centimetres of a place on the ground plan */
	/** For every point of the track: -1 or 1 = rock stands in the cart's way on that side */
	TArray<int8> TightPlaces() const;
	bool NearTrack(const FVector2D& At, float Distance) const;

	/** > 0 inside rock, < 0 in air, about centimetres. Only the listed segments and rooms are looked at. */
	float RockAt(const FVector& P, const TArray<int32>& NearSegments, const TArray<int32>& NearRooms) const;
	float RockAt(const FVector& P) const;
	/** Floor of the cave at a place on the ground plan; false = solid rock there */
	bool FloorAt(const FVector2D& At, float& OutZ) const;
	/** Segments and rooms that matter within a rectangle of the ground plan, and the heights they span; false = nothing there */
	bool Gather(const FBox2D& Area, TArray<int32>& OutSegments, TArray<int32>& OutRooms, float& OutLow, float& OutHigh) const;

	/** The hall never changes: whoever stands in it keeps standing when a new day begins */
	static constexpr float HallRadius = 540.f;
	static constexpr float HallHeight = 440.f;
	/** G-45: the elevator rises this far to the upper station, a chamber over the hall. It is the same every day too. */
	static constexpr float StationZ = 800.f;
	static constexpr float StationHeight = 430.f;
	/** Foot of the post with the call lever, on both floors */
	static inline const FVector CallPost = FVector(212.0, 205.0, 0.0);
	/** The ground plan's grid */
	static constexpr float Spacing = 1400.f;
	static constexpr int32 Columns = 5;
	static constexpr int32 Rows = 5;

private:
	TArray<FCaveSegment> Segments;
	TArray<int32> AllSegments;
	TArray<int32> AllRooms;
	FVector NoiseShift = FVector::ZeroVector;

	void AddCorridor(FRandomStream& Rand, int32 From, int32 To, bool bMain, bool bNarrow);
	void PlaceRocks(FRandomStream& Rand, const FDailyCaveOrder& Order);
	void PlaceProps(FRandomStream& Rand, const FDailyCaveOrder& Order);
	void AddProp(ECaveProp Prop, const FTransform& At) { Props[static_cast<int32>(Prop)].Add(At); }
	float CeilingAt(const FVector& Floor) const;
	/** Shaft of the elevator and upper station: > 0 inside rock, < 0 in air */
	float StationRockAt(const FVector& P) const;
};
