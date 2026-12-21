#include "WorkStations/DailyCaveLayout.h"

namespace
{
	/** Half the width of a rock on the ground, by size */
	constexpr float RockRadius[3] = { 40.f, 70.f, 125.f };

	/** Two octaves of cheap waves, 0..1 */
	float CaveWaves(const FVector& P, float Size)
	{
		const FVector Q = P / Size;
		const float A = FMath::Sin(Q.X * 1.3f + Q.Y * 0.8f + 1.7f * FMath::Sin(Q.Z * 0.9f)) + FMath::Cos(Q.Y * 1.1f - Q.Z * 1.4f + 0.6f);
		const float B = FMath::Sin(Q.X * 2.9f - Q.Z * 2.3f + 2.f) + FMath::Cos(Q.Y * 3.1f + Q.X * 1.7f);
		return FMath::Clamp(0.5f + 0.18f * A + 0.08f * B, 0.f, 1.f);
	}

	/** Distance to a passage with rounded upper corners; < 0 inside. Side = distance from its axis. */
	float CavePassage(float Side, float Z, float HalfWidth, float Height, float Corner)
	{
		const float QX = Side - (HalfWidth - Corner);
		const float QZ = Z - (Height - Corner);
		return FMath::Sqrt(FMath::Square(FMath::Max(QX, 0.f)) + FMath::Square(FMath::Max(QZ, 0.f))) + FMath::Min(FMath::Max(QX, QZ), 0.f) - Corner;
	}

	/** Two passages that run into each other get a rounded edge */
	float SoftMin(float A, float B, float Soft)
	{
		const float H = FMath::Max(Soft - FMath::Abs(A - B), 0.f) / Soft;
		return FMath::Min(A, B) - H * H * Soft * 0.25f;
	}

	template <typename T>
	void Shuffle(TArray<T>& List, FRandomStream& Rand)
	{
		for (int32 i = List.Num() - 1; i > 0; --i)
		{
			List.Swap(i, Rand.RandRange(0, i));
		}
	}

	/** Point and direction at a distance along a line of points */
	FVector WalkAlong(const TArray<FVector>& Points, float Along, FVector* OutDirection)
	{
		for (int32 i = 0; i + 1 < Points.Num(); ++i)
		{
			const FVector Step = Points[i + 1] - Points[i];
			const float Length = static_cast<float>(Step.Size());
			if (Along <= Length || i + 2 == Points.Num())
			{
				if (OutDirection)
				{
					*OutDirection = Step.GetSafeNormal();
				}
				return Points[i] + Step.GetSafeNormal() * FMath::Clamp(Along, 0.f, Length);
			}
			Along -= Length;
		}
		if (OutDirection)
		{
			*OutDirection = FVector::ForwardVector;
		}
		return Points.Num() ? Points[0] : FVector::ZeroVector;
	}

	float LengthOf(const TArray<FVector>& Points)
	{
		float Length = 0.f;
		for (int32 i = 0; i + 1 < Points.Num(); ++i)
		{
			Length += static_cast<float>(FVector::Dist(Points[i], Points[i + 1]));
		}
		return Length;
	}
}

void FDailyCaveLayout::Make(const FDailyCaveOrder& Order)
{
	*this = FDailyCaveLayout();
	FRandomStream Rand(Order.Seed);
	NoiseShift = FVector(Rand.FRandRange(0.f, 9000.f), Rand.FRandRange(0.f, 9000.f), 0.f);

	// ---- places on a shaken grid; the hall is always the middle of the near side ----
	auto Cell = [](int32 C, int32 R) { return C * Rows + R; };
	constexpr int32 HallCell = 2; // column 0, row 2
	TArray<FVector> Place;
	TArray<int32> RoomOf;
	Place.SetNum(Columns * Rows);
	RoomOf.Init(INDEX_NONE, Columns * Rows);
	for (int32 C = 0; C < Columns; ++C)
	{
		for (int32 R = 0; R < Rows; ++R)
		{
			const float X = FMath::Max(C * Spacing + Rand.FRandRange(-200.f, 200.f), -130.f);
			const float Y = FMath::Clamp((R - 2) * Spacing + Rand.FRandRange(-200.f, 200.f), -2780.f, 2780.f);
			Place[Cell(C, R)] = FVector(X, Y, 0.f);
		}
	}
	Place[HallCell] = FVector::ZeroVector;

	auto AddRoom = [&](int32 At, float Z, bool bMain)
	{
		FCaveRoom Room;
		Room.At = FVector(Place[At].X, Place[At].Y, Z);
		Room.Column = At / Rows;
		Room.Row = At % Rows;
		Room.bMain = bMain;
		RoomOf[At] = Rooms.Add(Room);
		return RoomOf[At];
	};
	AddRoom(HallCell, 0.f, true);

	// ---- the main gallery: from the hall downhill to the far side, changing rows on the way ----
	struct FLink { int32 From; int32 To; bool bMain; bool bNarrow; };
	TArray<FLink> Links;
	auto Join = [&](int32 From, int32 To, bool bMain, bool bNarrow)
	{
		Links.Add({ From, To, bMain, bNarrow });
		Rooms[From].Links += 1;
		Rooms[To].Links += 1;
	};
	{
		int32 Row = 2;
		int32 Last = 0;
		float Z = 0.f;
		for (int32 C = 1; C < Columns; ++C)
		{
			Z -= C == 1 ? Rand.FRandRange(35.f, 55.f) : Rand.FRandRange(55.f, 95.f); // the hall leaves less room for a slope
			int32 Next = AddRoom(Cell(C, Row), Z, true);
			Join(Last, Next, true, false);
			Last = Next;
			const int32 Turn = Rand.RandRange(-1, 1);
			if (Turn != 0 && Row + Turn >= 0 && Row + Turn < Rows)
			{
				Row += Turn;
				Z -= Rand.FRandRange(45.f, 80.f);
				Next = AddRoom(Cell(C, Row), Z, true);
				Join(Last, Next, true, false);
				Last = Next;
			}
		}
	}

	// ---- side corridors: the cave grows from what is there until it is big enough ----
	const FIntPoint Ways[4] = { {1, 0}, {-1, 0}, {0, 1}, {0, -1} };
	const int32 Wanted = Rand.RandRange(18, 20);
	for (int32 Try = 0; Rooms.Num() < Wanted && Try < 600; ++Try)
	{
		const int32 From = Rand.RandRange(0, Rooms.Num() - 1);
		const FIntPoint Way = Ways[Rand.RandRange(0, 3)];
		const int32 C = Rooms[From].Column + Way.X;
		const int32 R = Rooms[From].Row + Way.Y;
		if (C < 0 || C >= Columns || R < 0 || R >= Rows || RoomOf[Cell(C, R)] != INDEX_NONE || Rooms[From].Links >= 4)
		{
			continue;
		}
		const float Z = FMath::Clamp(static_cast<float>(Rooms[From].At.Z) + Rand.FRandRange(-90.f, 70.f) * (From == 0 ? 0.5f : 1.f), -640.f, 60.f);
		const int32 New = AddRoom(Cell(C, R), Z, false);
		Join(From, New, false, false);
	}

	// ---- a few extra links make it a maze with ways round; two of them are the narrow squeezes ----
	TArray<FIntPoint> Extra;
	for (int32 A = 0; A < Rooms.Num(); ++A)
	{
		for (int32 B = A + 1; B < Rooms.Num(); ++B)
		{
			const int32 Steps = FMath::Abs(Rooms[A].Column - Rooms[B].Column) + FMath::Abs(Rooms[A].Row - Rooms[B].Row);
			const bool bJoined = Links.ContainsByPredicate([A, B](const FLink& L) { return (L.From == A && L.To == B) || (L.From == B && L.To == A); });
			if (Steps == 1 && !bJoined && A != 0 && FMath::Abs(Rooms[A].At.Z - Rooms[B].At.Z) < 115.f)
			{
				Extra.Add(FIntPoint(A, B));
			}
		}
	}
	Shuffle(Extra, Rand);
	for (int32 i = 0; i < FMath::Min(5, Extra.Num()); ++i)
	{
		Join(Extra[i].X, Extra[i].Y, false, i < 2);
	}

	// ---- what the places are ----
	TArray<int32> GasChoices;
	for (int32 i = 1; i < Rooms.Num(); ++i)
	{
		FCaveRoom& Room = Rooms[i];
		const bool bDeadEnd = Room.Links == 1;
		if (Room.bMain)
		{
			Room.Radius = Rand.FRandRange(240.f, 330.f);
			Room.Height = Rand.FRandRange(360.f, 440.f);
		}
		else if (bDeadEnd || Rand.FRand() < 0.55f)
		{
			Room.Kind = ECaveRoom::Room;
			Room.Radius = Rand.FRandRange(300.f, 410.f);
			Room.Height = Rand.FRandRange(370.f, 520.f);
			GasChoices.Add(i);
		}
		else
		{
			Room.Radius = Rand.FRandRange(170.f, 215.f);
			Room.Height = Rand.FRandRange(290.f, 340.f);
		}
	}
	Rooms[0].Radius = HallRadius;
	Rooms[0].Height = HallHeight;
	Rooms[0].Kind = ECaveRoom::Hall;
	Shuffle(GasChoices, Rand);
	for (int32 i = 0; i < FMath::Min(Order.GasRooms, GasChoices.Num()); ++i)
	{
		// One of each in turn, so every day has both
		Rooms[GasChoices[i]].Kind = i % 2 == 0 ? ECaveRoom::QuickGas : ECaveRoom::HeavyGas;
	}

	for (const FLink& L : Links)
	{
		AddCorridor(Rand, L.From, L.To, L.bMain, L.bNarrow);
	}
	for (int32 i = 0; i < Segments.Num(); ++i)
	{
		AllSegments.Add(i);
	}
	for (int32 i = 0; i < Rooms.Num(); ++i)
	{
		AllRooms.Add(i);
	}

	// ---- the main track runs through the main corridors, from the edge of the hall's cage to the far end ----
	for (const FCaveCorridor& C : Corridors)
	{
		if (C.bMain)
		{
			for (const FVector& P : C.Points)
			{
				if (Track.Num() == 0 || FVector::Dist2D(Track.Last(), P) > 60.f)
				{
					Track.Add(P);
				}
			}
		}
	}
	// The gallery turns in its rooms: cut the corners, so that the track bends instead of breaking
	for (int32 Round = 0; Round < 3 && Track.Num() > 2; ++Round)
	{
		TArray<FVector> Smooth;
		Smooth.Add(Track[0]);
		for (int32 i = 0; i + 1 < Track.Num(); ++i)
		{
			Smooth.Add(FMath::Lerp(Track[i], Track[i + 1], 0.25f));
			Smooth.Add(FMath::Lerp(Track[i], Track[i + 1], 0.75f));
		}
		Smooth.Add(Track.Last());
		Track = MoveTemp(Smooth);
	}
	TrackLength = LengthOf(Track);
	for (FVector& P : Track)
	{
		float Z = 0.f;
		if (FloorAt(FVector2D(P), Z))
		{
			P.Z = Z;
		}
	}

	PlaceRocks(Rand, Order);
	PlaceProps(Rand, Order);
}

void FDailyCaveLayout::AddCorridor(FRandomStream& Rand, int32 From, int32 To, bool bMain, bool bNarrow)
{
	const FCaveRoom& A = Rooms[From];
	const FCaveRoom& B = Rooms[To];
	FCaveCorridor C;
	C.From = From;
	C.To = To;
	C.bMain = bMain;
	C.bNarrow = bNarrow;
	C.HalfWidth = bMain ? 215.f : (bNarrow ? 64.f : Rand.FRandRange(118.f, 150.f));
	C.Height = bMain ? 335.f : (bNarrow ? 222.f : Rand.FRandRange(262.f, 300.f));

	// A bow between the two places; flat inside them, sloping only in between
	const FVector2D PA(A.At);
	const FVector2D PB(B.At);
	const FVector2D Way = PB - PA;
	const float Length = static_cast<float>(Way.Size());
	const FVector2D Across = FVector2D(-Way.Y, Way.X) / Length;
	const FVector2D Middle = (PA + PB) * 0.5 + Across * Rand.FRandRange(60.f, 150.f) * (Rand.FRand() < 0.5f ? -1.f : 1.f);
	const float FlatA = FMath::Clamp((A.Radius + 40.f) / Length, 0.f, 0.45f);
	const float FlatB = FMath::Clamp((B.Radius + 40.f) / Length, 0.f, 0.45f);
	constexpr int32 Pieces = 10;
	for (int32 i = 0; i <= Pieces; ++i)
	{
		const float T = static_cast<float>(i) / Pieces;
		const FVector2D P = FMath::Lerp(FMath::Lerp(PA, Middle, T), FMath::Lerp(Middle, PB, T), T);
		const float Z = FMath::Lerp(static_cast<float>(A.At.Z), static_cast<float>(B.At.Z), FMath::SmoothStep(FlatA, 1.f - FlatB, T));
		C.Points.Add(FVector(P, Z));
	}
	for (int32 i = 0; i < Pieces; ++i)
	{
		FCaveSegment S;
		S.A = FVector2D(C.Points[i]);
		S.B = FVector2D(C.Points[i + 1]);
		S.ZA = static_cast<float>(C.Points[i].Z);
		S.ZB = static_cast<float>(C.Points[i + 1].Z);
		S.HalfWidth = C.HalfWidth;
		S.Height = C.Height;
		Segments.Add(S);
	}
	Corridors.Add(MoveTemp(C));
}

FVector FDailyCaveLayout::OnTrack(float Along, FVector* OutDirection) const
{
	return WalkAlong(Track, Along, OutDirection);
}

// =====================================================================================================================
// Shape of the rock
// =====================================================================================================================

bool FDailyCaveLayout::Gather(const FBox2D& Area, TArray<int32>& OutSegments, TArray<int32>& OutRooms, float& OutLow, float& OutHigh) const
{
	OutSegments.Reset();
	OutRooms.Reset();
	OutLow = TNumericLimits<float>::Max();
	OutHigh = TNumericLimits<float>::Lowest();
	constexpr float Reach = 190.f;
	for (int32 i = 0; i < Segments.Num(); ++i)
	{
		const FCaveSegment& S = Segments[i];
		FBox2D Box(ForceInit);
		Box += S.A;
		Box += S.B;
		if (Box.ExpandBy(S.HalfWidth + Reach).Intersect(Area))
		{
			OutSegments.Add(i);
			OutLow = FMath::Min(OutLow, FMath::Min(S.ZA, S.ZB));
			OutHigh = FMath::Max(OutHigh, FMath::Max(S.ZA, S.ZB) + S.Height);
		}
	}
	for (int32 i = 0; i < Rooms.Num(); ++i)
	{
		const FCaveRoom& R = Rooms[i];
		if (FBox2D(FVector2D(R.At), FVector2D(R.At)).ExpandBy(R.Radius + Reach).Intersect(Area))
		{
			OutRooms.Add(i);
			OutLow = FMath::Min(OutLow, static_cast<float>(R.At.Z));
			OutHigh = FMath::Max(OutHigh, static_cast<float>(R.At.Z) + R.Height);
		}
	}
	return OutSegments.Num() + OutRooms.Num() > 0;
}

float FDailyCaveLayout::RockAt(const FVector& P) const
{
	return RockAt(P, AllSegments, AllRooms);
}

float FDailyCaveLayout::RockAt(const FVector& P, const TArray<int32>& NearSegments, const TArray<int32>& NearRooms) const
{
	constexpr float Solid = 400.f;
	constexpr float FloorReach = 130.f;
	const FVector2D At(P);
	const float PZ = static_cast<float>(P.Z);
	float Wall = Solid;
	float Weights = 0.f;
	float Heights = 0.f;
	for (const int32 i : NearSegments)
	{
		const FCaveSegment& S = Segments[i];
		const FVector2D Way = S.B - S.A;
		const float T = FMath::Clamp(static_cast<float>(FVector2D::DotProduct(At - S.A, Way) / FMath::Max(1.0, Way.SizeSquared())), 0.f, 1.f);
		const float Side = static_cast<float>(FVector2D::Distance(At, S.A + Way * T));
		if (Side > S.HalfWidth + FloorReach)
		{
			continue;
		}
		const float Floor = FMath::Lerp(S.ZA, S.ZB, T);
		const float W = FMath::Square(S.HalfWidth + FloorReach - Side);
		Weights += W;
		Heights += W * Floor;
		Wall = SoftMin(Wall, CavePassage(Side, PZ - Floor, S.HalfWidth, S.Height, FMath::Min(S.HalfWidth * 0.75f, 110.f)), 60.f);
	}
	for (const int32 i : NearRooms)
	{
		const FCaveRoom& R = Rooms[i];
		const float Side = static_cast<float>(FVector2D::Distance(At, FVector2D(R.At)));
		if (Side > R.Radius + FloorReach)
		{
			continue;
		}
		const float Floor = static_cast<float>(R.At.Z);
		const float W = FMath::Square(R.Radius + FloorReach - Side);
		Weights += W;
		Heights += W * Floor;
		Wall = SoftMin(Wall, CavePassage(Side, PZ - Floor, R.Radius, R.Height, FMath::Min(R.Radius * 0.7f, 230.f)), 60.f);
	}
	if (Weights <= 0.f)
	{
		return Solid;
	}
	const float Floor = Heights / Weights;
	const float Up = PZ - Floor;

	// Walls and ceiling are rough outwards only, so the passages never get narrower than planned; the floor stays walkable
	const FVector N = P + NoiseShift;
	const float WallPart = FMath::SmoothStep(5.f, 90.f, Up);
	const float Air = Wall - (46.f * CaveWaves(N, 135.f) + 15.f * CaveWaves(N, 47.f)) * WallPart;
	return FMath::Max(Air, -(Up + 8.f * CaveWaves(N, 95.f)));
}

bool FDailyCaveLayout::FloorAt(const FVector2D& At, float& OutZ) const
{
	// From the middle of the air at this place down to the ground
	TArray<int32> S, R;
	float Low = 0.f;
	float High = 0.f;
	if (!Gather(FBox2D(At - FVector2D(1.0), At + FVector2D(1.0)), S, R, Low, High))
	{
		return false;
	}
	float LastAir = TNumericLimits<float>::Max();
	bool bAir = false;
	for (float Z = Low - 30.f; Z < High; Z += 4.f)
	{
		if (RockAt(FVector(At, Z), S, R) < 0.f)
		{
			LastAir = Z;
			bAir = true;
			break;
		}
	}
	OutZ = LastAir;
	return bAir;
}

float FDailyCaveLayout::CeilingAt(const FVector& Floor) const
{
	TArray<int32> S, R;
	float Low = 0.f;
	float High = 0.f;
	Gather(FBox2D(FVector2D(Floor) - FVector2D(1.0), FVector2D(Floor) + FVector2D(1.0)), S, R, Low, High);
	float Z = static_cast<float>(Floor.Z) + 60.f;
	while (Z < High + 120.f && RockAt(FVector(FVector2D(Floor), Z), S, R) < 0.f)
	{
		Z += 6.f;
	}
	return Z;
}

// =====================================================================================================================
// Rocks
// =====================================================================================================================

void FDailyCaveLayout::PlaceRocks(FRandomStream& Rand, const FDailyCaveOrder& Order)
{
	auto Fits = [this](const FVector2D& At, float Radius, float Closeness)
	{
		if (At.Size() < HallRadius + 60.f + Radius)
		{
			return false; // the hall stays free
		}
		for (const FCaveRock& Other : Rocks)
		{
			if (FVector2D::Distance(At, FVector2D(Other.At)) < (Radius + RockRadius[Other.Size] * Other.Scale) * Closeness)
			{
				return false;
			}
		}
		return true;
	};
	auto NearTrack = [this](const FVector2D& At, float Distance)
	{
		for (int32 i = 0; i + 1 < Track.Num(); ++i)
		{
			if (FMath::PointDistToSegment(FVector(At, 0.0), FVector(FVector2D(Track[i]), 0.0), FVector(FVector2D(Track[i + 1]), 0.0)) < Distance)
			{
				return true;
			}
		}
		return false;
	};
	auto Put = [&](const FVector2D& At, uint8 Size, float Scale, float Closeness)
	{
		float Z = 0.f;
		const float Radius = RockRadius[Size] * Scale;
		if (!Fits(At, Radius, Closeness) || NearTrack(At, 80.f + Radius) || !FloorAt(At, Z))
		{
			return false;
		}
		FCaveRock Rock;
		Rock.At = FVector(At, Z);
		Rock.Yaw = Rand.FRandRange(0.f, 360.f);
		Rock.Scale = Scale;
		Rock.Size = Size;
		Rock.Variant = static_cast<uint8>(Rand.RandRange(0, 1));
		Rocks.Add(Rock);
		return true;
	};

	// 1. Rocks that close a side corridor: a big one in the middle, an ordinary one in each gap beside it
	for (FCaveCorridor& C : Corridors)
	{
		if (C.bMain || C.bNarrow || Rand.FRand() > 0.5f)
		{
			continue;
		}
		FVector Way;
		const float Length = LengthOf(C.Points);
		const float From = Rooms[C.From].Radius + 160.f;
		const float To = Length - Rooms[C.To].Radius - 160.f;
		const FVector Middle = WalkAlong(C.Points, To > From ? Rand.FRandRange(From, To) : 0.5f * Length, &Way);
		const FVector2D Across(-Way.Y, Way.X);
		const int32 First = Rocks.Num();
		if (Put(FVector2D(Middle), 2, FMath::Max(1.f, (C.HalfWidth + 8.f) / RockRadius[2]), 0.9f))
		{
			C.bPlugged = true;
			// Its broad side across the corridor
			Rocks[First].Yaw = FMath::RadiansToDegrees(FMath::Atan2(static_cast<float>(Across.Y), static_cast<float>(Across.X))) + Rand.FRandRange(-10.f, 10.f);
			for (const float Side : { -1.f, 1.f })
			{
				Put(FVector2D(Middle) + Across * Side * (C.HalfWidth + 32.f) + FVector2D(Way) * Rand.FRandRange(-45.f, 45.f), 1, Rand.FRandRange(0.95f, 1.15f), 0.45f);
			}
		}
	}

	// 2. Rooms: a big rock at the back, others round the wall. Gas rooms hold the most.
	for (int32 i = 1; i < Rooms.Num(); ++i)
	{
		const FCaveRoom& Room = Rooms[i];
		if (Room.Kind != ECaveRoom::Room && !IsGasRoom(Room.Kind))
		{
			continue;
		}
		const bool bGas = IsGasRoom(Room.Kind);
		const FVector2D Middle(Room.At);
		const int32 Big = bGas ? 2 : (Rand.FRand() < 0.7f ? 1 : 0);
		const int32 Ordinary = bGas ? 3 : 2;
		const int32 Small = Rand.RandRange(1, 3);
		for (int32 n = 0; n < Big + Ordinary + Small; ++n)
		{
			const uint8 Size = n < Big ? 2 : (n < Big + Ordinary ? 1 : 0);
			for (int32 Try = 0; Try < 8; ++Try)
			{
				const float Angle = Rand.FRandRange(0.f, UE_TWO_PI);
				const float Out = Room.Radius - RockRadius[Size] * Rand.FRandRange(0.5f, 1.1f);
				if (Put(Middle + FVector2D(FMath::Cos(Angle), FMath::Sin(Angle)) * Out, Size, Rand.FRandRange(0.88f, 1.12f), 0.95f))
				{
					break;
				}
			}
		}
	}

	// 3. Along the corridors, against the walls, until the day has its number
	struct FSpot { FVector2D At; uint8 Size; };
	TArray<FSpot> Spots;
	for (const FCaveCorridor& C : Corridors)
	{
		if (C.bNarrow)
		{
			continue;
		}
		const float Length = LengthOf(C.Points);
		for (float Along = 200.f; Along < Length - 200.f; Along += Rand.FRandRange(130.f, 260.f))
		{
			FVector Way;
			const FVector P = WalkAlong(C.Points, Along, &Way);
			const float Side = Rand.FRand() < 0.5f ? -1.f : 1.f;
			const uint8 Size = Rand.FRand() < 0.45f ? 1 : 0;
			Spots.Add({ FVector2D(P) + FVector2D(-Way.Y, Way.X) * Side * (C.HalfWidth - (Size == 1 ? 8.f : 14.f)), Size });
		}
	}
	Shuffle(Spots, Rand);
	for (int32 i = 0; i < Spots.Num() && Rocks.Num() < Order.RockCount; ++i)
	{
		Put(Spots[i].At, Spots[i].Size, Rand.FRandRange(0.85f, 1.15f), 1.05f);
	}
	NumFixedRocks = Rocks.Num();

	// 4. Loose stones over the corridors, for a day that shakes
	for (int32 Try = 0; Try < Order.LooseStones * 6 && Rocks.Num() - NumFixedRocks < Order.LooseStones; ++Try)
	{
		const FCaveCorridor& C = Corridors[Rand.RandRange(0, Corridors.Num() - 1)];
		if (C.bNarrow)
		{
			continue;
		}
		FVector Way;
		const FVector P = WalkAlong(C.Points, Rand.FRandRange(200.f, LengthOf(C.Points) - 200.f), &Way);
		const float Side = (Rand.FRand() < 0.5f ? -1.f : 1.f) * (C.bMain ? Rand.FRandRange(125.f, 185.f) : Rand.FRandRange(20.f, 85.f));
		if (Put(FVector2D(P) + FVector2D(-Way.Y, Way.X) * Side, 0, Rand.FRandRange(0.7f, 0.95f), 1.1f))
		{
			Rocks.Last().bLoose = true;
			Rocks.Last().CeilingZ = CeilingAt(Rocks.Last().At);
		}
	}
}

// =====================================================================================================================
// Rails, timber, lanterns
// =====================================================================================================================

void FDailyCaveLayout::PlaceProps(FRandomStream& Rand, const FDailyCaveOrder& Order)
{
	auto AlongYaw = [](const FVector& Way) { return FRotationMatrix::MakeFromXZ(Way, FVector::UpVector).Rotator(); };

	// ---- track ----
	constexpr float RailLength = 146.f; // pieces of 150 cm that overlap a little
	constexpr float FirstRail = 300.f;
	for (float Along = FirstRail; Along < TrackLength - 80.f; Along += RailLength)
	{
		FVector Way;
		const FVector P = OnTrack(Along, &Way);
		const FVector Ahead = OnTrack(Along + 60.f);
		const FVector Behind = OnTrack(Along - 60.f);
		AddProp(ECaveProp::Rail, FTransform(AlongYaw((Ahead - Behind).GetSafeNormal()), (Ahead + Behind) * 0.5 + FVector(0.0, 0.0, 1.0)));
	}
	auto AddCart = [&](const FVector& At, const FVector& Way, float Along)
	{
		FCaveCart Cart;
		Cart.At = At;
		Cart.Rotation = AlongYaw(Way);
		Cart.Along = Along;
		Carts.Add(Cart);
	};
	{
		FVector Way;
		const float Along = Rand.FRandRange(900.f, 1500.f);
		const FVector P = OnTrack(Along, &Way);
		AddCart(P + FVector(0.0, 0.0, 14.0), Way, Along);
	}

	for (FCaveCorridor& C : Corridors)
	{
		if (C.bMain || C.bNarrow)
		{
			continue;
		}
		const float Length = LengthOf(C.Points);
		C.bTimber = Rand.FRand() < Order.SideTimberChance;
		if (Rand.FRand() < Order.SideRailChance)
		{
			// Abandoned: pieces are missing or torn, and the rails keep clear of the rocks
			C.bRails = true;
			for (float Along = 120.f; Along < Length - 120.f; Along += RailLength)
			{
				const float Luck = Rand.FRand();
				FVector Way;
				const FVector P = WalkAlong(C.Points, Along, &Way);
				if (Luck < 0.14f || FVector2D(P).Size() < HallRadius)
				{
					continue;
				}
				float Z = 0.f;
				FloorAt(FVector2D(P), Z);
				const FVector At(FVector2D(P), Z + 1.f);
				FRotator Rot = AlongYaw(Way);
				Rot.Yaw += Rand.FRandRange(-3.f, 3.f);
				AddProp(Luck < 0.32f ? ECaveProp::BrokenRail : ECaveProp::Rail, FTransform(Rot, At));
			}
		}
	}

	// Extra carts of the old mine stand on side rails, or lie on their side next to the main track
	TArray<int32> RailWays;
	for (int32 i = 0; i < Corridors.Num(); ++i)
	{
		if (Corridors[i].bRails)
		{
			RailWays.Add(i);
		}
	}
	Shuffle(RailWays, Rand);
	auto RockNear = [this](const FVector2D& At, float Distance)
	{
		return Rocks.ContainsByPredicate([&](const FCaveRock& R) { return !R.bLoose && FVector2D::Distance(At, FVector2D(R.At)) < Distance + RockRadius[R.Size] * R.Scale; });
	};
	for (int32 i = 0; i < RailWays.Num() && Carts.Num() < 1 + Order.OldCarts; ++i)
	{
		const FCaveCorridor& C = Corridors[RailWays[i]];
		for (int32 Try = 0; Try < 6; ++Try)
		{
			FVector Way;
			const FVector P = WalkAlong(C.Points, LengthOf(C.Points) * Rand.FRandRange(0.3f, 0.7f), &Way);
			float Z = 0.f;
			if (!RockNear(FVector2D(P), 60.f) && FloorAt(FVector2D(P), Z))
			{
				AddCart(FVector(FVector2D(P), Z + 14.f), Way, 0.f);
				if (Rand.FRand() < 0.4f)
				{
					// Derailed and tipped against the wall
					Carts.Last().Rotation.Yaw += 24.f;
					Carts.Last().Rotation.Roll = 14.f;
				}
				break;
			}
		}
	}

	// ---- timber and lanterns of the main gallery ----
	auto AddLamp = [this](const FVector& At, bool bBlue)
	{
		AddProp(bBlue ? ECaveProp::BlueLamp : ECaveProp::Lamp, FTransform(At));
		Lights.Add({ At - FVector(0.0, 0.0, 46.0), bBlue ? ELight::Blue : ELight::Lantern });
	};
	int32 Frame = 0;
	for (float Along = HallRadius + 130.f; Along < TrackLength - 60.f; Along += FMath::Max(300.f, Order.TimberEveryCm) * Rand.FRandRange(0.85f, 1.15f))
	{
		FVector Way;
		const FVector P = OnTrack(Along, &Way);
		// Not inside the rooms the gallery passes through: the frames fit the corridor only
		const bool bInRoom = Rooms.ContainsByPredicate([&P](const FCaveRoom& R) { return FVector::Dist2D(R.At, P) < R.Radius + 25.f; });
		if (bInRoom)
		{
			continue;
		}
		const FRotator Rot = AlongYaw(FVector(Way.X, Way.Y, 0.0).GetSafeNormal());
		AddProp(ECaveProp::Arch, FTransform(Rot, P, FVector(0.8f, 0.63f, 0.80f)));
		if (Frame++ % 2 == 0)
		{
			AddLamp(P + FVector(0.0, 0.0, 292.0), false);
		}
	}
	for (const FCaveCorridor& C : Corridors)
	{
		if (!C.bTimber)
		{
			continue;
		}
		const float Length = LengthOf(C.Points);
		for (float Along = Rooms[C.From].Radius + 110.f; Along < Length - Rooms[C.To].Radius - 90.f; Along += Rand.FRandRange(300.f, 420.f))
		{
			FVector Way;
			const FVector P = WalkAlong(C.Points, Along, &Way);
			const FVector Across(-Way.Y, Way.X, 0.0);
			const FRotator Rot = AlongYaw(FVector(Way.X, Way.Y, 0.0).GetSafeNormal());
			const float Out = C.HalfWidth - 6.f;
			if (RockNear(FVector2D(P + Across * Out), 14.f) || RockNear(FVector2D(P - Across * Out), 14.f))
			{
				continue;
			}
			const float PostHeight = C.Height - 40.f;
			for (const float Side : { -1.f, 1.f })
			{
				AddProp(ECaveProp::Post, FTransform(Rot + FRotator(0.f, 0.f, Side * Rand.FRandRange(0.f, 4.f)), P + Across * Side * Out + FVector(0.0, 0.0, PostHeight * 0.5 - 6.0), FVector(1.f, 1.f, PostHeight / 208.f)));
			}
			// The beam runs along its own X
			AddProp(ECaveProp::Beam, FTransform(Rot + FRotator(Rand.FRandRange(-2.f, 2.f), 90.f, 0.f), P + FVector(0.0, 0.0, PostHeight - 4.0), FVector((Out + 22.f) / 102.f, 1.f, 1.f)));
		}
	}

	// ---- hall: four lanterns, a lever beside the track, some freight ----
	for (const FVector2D& Corner : { FVector2D(-290.0, -290.0), FVector2D(290.0, 290.0), FVector2D(-290.0, 290.0), FVector2D(290.0, -290.0) })
	{
		AddLamp(FVector(Corner, FMath::Min(CeilingAt(FVector(Corner, 0.0)) + 4.f, 440.f)), false);
	}
	{
		FVector Way;
		const FVector P = OnTrack(FirstRail + 330.f, &Way);
		AddProp(ECaveProp::Lever, FTransform(AlongYaw(Way), P + FVector(-Way.Y, Way.X, 0.0) * 118.0));
		AddProp(ECaveProp::Crates, FTransform(FRotator(0.f, 20.f, 0.f), FVector(-395.f, 170.f, -4.f)));
		AddProp(ECaveProp::Sacks, FTransform(FRotator(0.f, 65.f, 0.f), FVector(-400.f, -150.f, -4.f)));
	}

	// ---- places ----
	for (int32 i = 1; i < Rooms.Num(); ++i)
	{
		const FCaveRoom& Room = Rooms[i];
		const bool bGas = IsGasRoom(Room.Kind);
		const FVector2D Middle(Room.At);
		auto Round = [&](float Out, float Clear, FVector& OutAt, float& OutAngle)
		{
			for (int32 Try = 0; Try < 10; ++Try)
			{
				OutAngle = Rand.FRandRange(0.f, UE_TWO_PI);
				const FVector2D P = Middle + FVector2D(FMath::Cos(OutAngle), FMath::Sin(OutAngle)) * (Room.Radius - Out);
				bool bFree = !RockNear(P, Clear);
				for (const FCaveCorridor& C : Corridors)
				{
					if (bFree && (C.From == i || C.To == i))
					{
						for (int32 n = 0; n + 1 < C.Points.Num(); ++n)
						{
							bFree &= FMath::PointDistToSegment(FVector(P, 0.0), FVector(FVector2D(C.Points[n]), 0.0), FVector(FVector2D(C.Points[n + 1]), 0.0)) > FMath::Min(C.HalfWidth, 150.f) * 0.8f + Clear;
						}
					}
				}
				float Z = 0.f;
				if (bFree && FloorAt(P, Z))
				{
					OutAt = FVector(P, Z);
					return true;
				}
			}
			return false;
		};
		FVector At;
		float Angle = 0.f;
		if (bGas)
		{
			float Z = 0.f;
			FloorAt(Middle, Z);
			const bool bQuick = Room.Kind == ECaveRoom::QuickGas;
			AddProp(bQuick ? ECaveProp::QuickVent : ECaveProp::HeavyVent, FTransform(FRotator(0.f, Rand.FRandRange(0.f, 360.f), 0.f), FVector(Middle, Z - 3.f)));
			Lights.Add({ FVector(Middle, Z + 75.f), bQuick ? ELight::QuickVent : ELight::HeavyVent });
		}
		// A lantern stands in every gas room (it burns blue: the warning) and in some of the others
		if ((bGas || Rand.FRand() < (Room.bMain ? 0.f : 0.3f)) && Round(45.f, 22.f, At, Angle))
		{
			const float Yaw = FMath::RadiansToDegrees(Angle) + 180.f; // its arm points into the room
			AddProp(bGas ? ECaveProp::BlueLanternPost : ECaveProp::LanternPost, FTransform(FRotator(0.f, Yaw, 0.f), At));
			Lights.Add({ At + FRotator(0.f, Yaw, 0.f).RotateVector(FVector(46.0, 0.0, 180.0)), bGas ? ELight::Blue : ELight::Lantern });
		}
		if (Room.Kind != ECaveRoom::Junction && Round(30.f, 55.f, At, Angle))
		{
			AddProp(ECaveProp::Stalagmites, FTransform(FRotator(0.f, Rand.FRandRange(0.f, 360.f), 0.f), At, FVector(Rand.FRandRange(0.6f, 0.95f))));
		}
		if (Room.Kind == ECaveRoom::Room && Rand.FRand() < 0.35f && Round(60.f, 50.f, At, Angle))
		{
			AddProp(Rand.FRand() < 0.5f ? ECaveProp::Crates : ECaveProp::Sacks, FTransform(FRotator(0.f, Rand.FRandRange(0.f, 360.f), 0.f), At, FVector(0.9f)));
		}
		if (Room.bMain && Order.OldCarts > 0 && Rand.FRand() < 0.6f && Round(40.f, 40.f, At, Angle))
		{
			AddProp(Rand.FRand() < 0.5f ? ECaveProp::Lever : ECaveProp::Crates, FTransform(FRotator(0.f, Rand.FRandRange(0.f, 360.f), 0.f), At, FVector(0.9f)));
		}
	}
}
