// Rocket Yard - G-43 / G-52: the plan of one day's mine. A seed and a few numbers always give the same mine, so the server
// only sends the seed and what has been dug. No engine objects in here: it can be worked out on any thread.
// One rule: brown soil is dug, black rock never. Open in the morning are the elevator's hall and one simple main corridor;
// stones, closed corridors, hidden rooms and gas pockets lie in the soil. Floor, ceiling and the outer edge are black rock.
#pragma once

#include "CoreMinimal.h"
#include "Math/RandomStream.h"

/** QuickGas: thin voice, quick body. HeavyGas: deep voice, slow body. Loot: rocks side by side. Old: chest and old cart.
 *  Treasure (G-227): every day one, in the soil behind the far end of the corridor: the big prize stands in it.
 *  Bay (G-354): open to the corridor from the start, a hard stone for the drill stands in it. */
enum class ECaveRoom : uint8 { Hall, End, Loot, Old, QuickGas, HeavyGas, Treasure, Bay };

/** G-227: how far in a place is, not how much has been dug, decides what lies there */
enum class ECaveZone : uint8 { Entrance, Middle, Deep };

inline bool IsGasRoom(ECaveRoom Kind) { return Kind == ECaveRoom::QuickGas || Kind == ECaveRoom::HeavyGas; }

/** G-227: how often stones hold one of the finds (percent, by ECaveZone) */
struct FCaveBedOdds
{
	float Percent[3] = { 0.f, 0.f, 0.f };
	/** A crystal that has to be peeled out: only in stones that are big enough for veins */
	bool bPeel = false;
};

/** What the plan needs to know about the day and the team */
struct FDailyCaveOrder
{
	int32 Seed = 1;
	/** G-227: where the two deeper zones begin (part of the way from the elevator to the far end) */
	float MiddleFrom = 0.25f;
	float DeepFrom = 0.65f;
	/** G-354: hard stones for the drill */
	int32 HardStones = 2;
	/** Rows of DT_CaveLuck */
	TArray<FCaveBedOdds> Beds;
	/** In a room full of stones finds are so much more likely */
	float RichRoom = 2.f;
	/** What a stone gives by size, and how much of it all stones of the entrance may give together */
	int32 StoneBySize[3] = { 1, 2, 4 };
	int32 EntranceStone = 14;
	/** G-66: from the elevator to the far end of the main corridor (cm, as the crow flies) */
	float LineLength = 6600.f;
	/** G-66: how deep the soil is on both sides of the corridor (cm) */
	float SoilDepth = 700.f;
	TArray<ECaveRoom> HiddenRooms;
	int32 ClosedWays = 1;
	int32 BuriedRocks = 40;
	/** Absurd finds that wait in the soil */
	int32 BuriedFinds = 2;
	/** Closed corridors have old rails, and a cart that was left there */
	bool bOldRails = false;
	/** Distance between the timber frames of the main corridor */
	float TimberEveryCm = 700.f;
	/** Loose stones in the ceiling, for a day that shakes */
	int32 LooseStones = 0;
	/** G-46: the station stands in a room of the map: only its shaft is cut into the rock */
	bool bStationInRoom = false;
};

/** One piece of a corridor: a straight line on the ground plan */
struct FCaveSegment
{
	FVector2D A = FVector2D::ZeroVector;
	FVector2D B = FVector2D::ZeroVector;
	float HalfWidth = 125.f;
	float Height = 280.f;
};

struct FCaveCorridor
{
	/** Middle of the floor */
	TArray<FVector> Points;
	float HalfWidth = 125.f;
	float Height = 280.f;
	bool bMain = false;
};

struct FCaveRoom
{
	FVector At = FVector::ZeroVector;
	float Radius = 200.f;
	float Height = 300.f;
	ECaveRoom Kind = ECaveRoom::Loot;
	float Yaw = 0.f;
};

/** A place in the soil that nobody sees until somebody digs into it: a closed corridor or a hidden room */
struct FCavePlace
{
	int32 Room = INDEX_NONE;
	int32 Corridor = INDEX_NONE;
};

/** A stone that can be broken. Size 0 = small, 1 = ordinary, 2 = big. */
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
	/** G-227: the find in it (row of DT_CaveLuck). It belongs to the plan: everybody sees the same bed before the first blow */
	static constexpr uint8 Plain = 255;
	uint8 Bed = Plain;

	/** Half its width on the ground */
	float Radius() const;
};

struct FCaveCart
{
	FVector At = FVector::ZeroVector;
	FRotator Rotation = FRotator::ZeroRotator;
	/** An old chest instead of a cart */
	bool bChest = false;
};

/** Things that only stand there */
enum class ECaveProp : uint8
{
	Rail, BrokenRail, Arch, Post, Beam, Lamp, BlueLamp, LanternPost, BlueLanternPost, Stalagmites, Pillar, Crates, Sacks, QuickVent, HeavyVent, Lever,
	Count
};

/** A piece of soil that is gone: a round column from the floor to the ceiling layer (x, y, radius) */
using FCaveDig = FVector3f;

/** One vertical line of the ground plan with everything the rock on it depends on; the heights are cheap then */
struct FCaveColumn
{
	FVector2D At = FVector2D::ZeroVector;
	float Floor = 0.f;
	/** Distance to what has been dug; < 0 inside */
	float Dig = 1000.f;
	/** Distance to the soil; > 0 = black rock */
	float Edge = 0.f;
	bool bStation = false;
	struct FOpen { float Side; float HalfWidth; float Height; float Corner; };
	TArray<FOpen, TInlineAllocator<16>> Open;
	bool IsSolid() const { return !bStation && Open.Num() == 0 && Dig > 120.f; }
};

/** G-354: a stone only the drill can split, and where the drill waits (the first bay only) */
struct FCaveBay
{
	/** Foot of the stone, X = its front, towards the corridor */
	FTransform Stone;
	FTransform Drill;
};

class FDailyCaveLayout
{
public:
	void Make(const FDailyCaveOrder& Order);

	/** The rooms from 2 on, as many as there are of these, are the bays */
	TArray<FCaveBay> Bays;
	/** This place belongs to a bay, or is so near to one */
	bool InBay(const FVector2D& At, float Beside) const;

	bool bStationInRoom = false;
	TArray<FCaveRoom> Rooms; // 0 = the elevator's hall, 1 = the end of the main corridor, then the hidden ones
	TArray<FCaveCorridor> Corridors; // 0 = the main one, then the closed ones
	TArray<FCavePlace> Places;
	TArray<FCaveRock> Rocks; // the loose ones come last
	int32 NumFixedRocks = 0;
	/** On the floor under the soil */
	TArray<FVector> Finds;
	/** Old carts and chests that only stand there (the cart that rolls is an actor of its own, ABrakeCart) */
	TArray<FCaveCart> Carts;
	TArray<FTransform> Props[static_cast<int32>(ECaveProp::Count)];
	/** G-227: old lanterns on the timber of the two deeper zones; X = away from the post */
	TArray<FTransform> WallLanterns;
	enum class ELight : uint8 { Lantern, Blue, Old, QuickVent, HeavyVent };
	/** Place = shines only when that hidden place is open (INDEX_NONE = always) */
	struct FLight { FVector At; ELight Kind; int32 Place; };
	TArray<FLight> Lights;
	/** Middle of the main track: from the middle of the elevator (0, 0, 0), straight out of its door along +X, downhill to the far end */
	TArray<FVector> Track;
	float TrackLength = 0.f;

	/** Middle of the track after so many centimetres, and its direction */
	FVector OnTrack(float Along, FVector* OutDirection = nullptr) const;
	/** For every point of the track: -1 or 1 = rock stands in the cart's way on that side */
	TArray<int8> TightPlaces() const;
	/** The track passes within so many centimetres of a place on the ground plan */
	bool NearTrack(const FVector2D& At, float Distance) const;
	/** G-157: the place in the middle of the track that is nearest to this one */
	FVector NearestOnTrack(const FVector2D& At) const;
	/** G-227: 0 = at the elevator .. 1 = at the far end of the track, for any place beside it too */
	float DepthAt(const FVector2D& At) const;
	ECaveZone ZoneAt(const FVector2D& At) const;

	// ---- the rock ----
	/** The floor is the same everywhere, so every tunnel meets the others at the right height */
	float FloorZ(const FVector2D& At) const;
	/** Distance to the edge of the soil; < 0 = soil, > 0 = black rock */
	float SoilEdge(const FVector2D& At) const;
	/** Distance to what is open without digging (hidden places too); < 0 inside */
	float OpenDistance(const FVector2D& At, bool bHiddenToo = true) const;
	/** Distance to the edge of a hidden place; < 0 inside */
	float PlaceDistance(int32 Place, const FVector2D& At) const;
	FVector PlaceMiddle(int32 Place) const;

	/** What matters within a rectangle of the ground plan */
	void Gather(const FBox2D& Area, TArray<int32>& OutSegments, TArray<int32>& OutRooms) const;
	void MakeColumn(const FVector2D& At, const TArray<int32>& NearSegments, const TArray<int32>& NearRooms, TConstArrayView<FCaveDig> Digs, FCaveColumn& Out) const;
	/** > 0 inside rock, < 0 in air, about centimetres. OutCut = the pick made this surface */
	float RockIn(const FCaveColumn& Column, float Z, bool* OutCut = nullptr) const;
	/** Nothing dug */
	float RockAt(const FVector& P) const;
	/** How much of the surface is soil: 1 = brown, 0 = black */
	float SoilPart(const FCaveColumn& Column, float Z) const;
	/** Height of the ceiling over a place on the floor, nothing dug */
	float CeilingAt(const FVector& Floor) const;

	FVector2D SoilMin = FVector2D::ZeroVector;
	FVector2D SoilMax = FVector2D::ZeroVector;

	/** The hall never changes: whoever stands in it keeps standing when a new day begins */
	static constexpr float HallRadius = 540.f;
	static constexpr float HallHeight = 440.f;
	/** G-45: the elevator rises this far to the upper station, a chamber over the hall. It is the same every day too. */
	static constexpr float StationZ = 800.f;
	static constexpr float StationHeight = 430.f;
	/** Foot of the post with the call lever, on both floors */
	static inline const FVector CallPost = FVector(212.0, 380.0, 0.0); // G-264: beside the cage, which is 6 m wide now
	/** Height of a dug tunnel; the ceiling layer over it is black */
	static constexpr float DigHeight = 252.f;
	/** G-66: round the elevator and for the first metres of the track everything is black rock; the soil begins here */
	static constexpr float SoilFrom = 900.f;

private:
	TArray<FCaveSegment> Segments;
	/** First segment of every corridor (and the end) */
	TArray<int32> SegmentsOf;
	FVector NoiseShift = FVector::ZeroVector;
	float SoilDepth = 700.f;
	/** G-227: behind the far end the soil is deeper, so that its last room is not right behind the wall */
	float BottomDepth = 950.f;
	float BottomX = 6600.f;
	float MiddleFrom = 0.25f;
	float DeepFrom = 0.65f;
	FVector2D EdgeShift = FVector2D::ZeroVector;

	/** Distance to the first corridors and rooms */
	float DistanceTo(const FVector2D& At, int32 LastSegment, int32 LastRoom) const;
	/** Along the corridor, on the side that is farther from the track */
	void PlaceBays(const FDailyCaveOrder& Order);
	int32 AddCorridor(const TArray<FVector2D>& Line, float HalfWidth, float Height, bool bMain);
	void MakeTrack();
	void PlaceTreasure(FRandomStream& Rand);
	void PlaceHidden(FRandomStream& Rand, const FDailyCaveOrder& Order);
	void PlaceRocks(FRandomStream& Rand, const FDailyCaveOrder& Order);
	void PlaceBeds(const FDailyCaveOrder& Order);
	void PlaceFinds(FRandomStream& Rand, const FDailyCaveOrder& Order);
	void PlaceProps(FRandomStream& Rand, const FDailyCaveOrder& Order);
	void AddProp(ECaveProp Prop, const FTransform& At) { Props[static_cast<int32>(Prop)].Add(At); }
	bool RockNear(const FVector2D& At, float Distance) const;
	/** Shaft of the elevator and upper station: > 0 inside rock, < 0 in air */
	float StationRockAt(const FVector& P) const;
};
