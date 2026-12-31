#include "WorkStations/DailyCaveLayout.h"

namespace
{
	/** Half the width of a rock on the ground, by size */
	constexpr float RockRadius[3] = { 40.f, 70.f, 125.f };
	/** Fall of the floor behind the hall: the cart rolls down by itself */
	constexpr float CaveSlope = 0.068f;
	constexpr float SlopeFrom = 560.f;
	/** G-227: the soil behind the far end is so deep, as long as the chunks reach (X of the last one) */
	constexpr float DeepestBottom = 950.f;
	constexpr float LastX = 8600.f;
	/** So far from the middle of the track nothing stands that the cart could touch */
	constexpr float BesideTrack = 92.f;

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

	/** A round line through a few points */
	TArray<FVector2D> RoundLine(const TArray<FVector2D>& P, int32 Pieces)
	{
		TArray<FVector2D> Line;
		for (int32 i = 0; i + 1 < P.Num(); ++i)
		{
			const FVector2D A = P[FMath::Max(0, i - 1)];
			const FVector2D B = P[i];
			const FVector2D C = P[i + 1];
			const FVector2D D = P[FMath::Min(P.Num() - 1, i + 2)];
			for (int32 k = 0; k < Pieces; ++k)
			{
				const double T = static_cast<double>(k) / Pieces;
				Line.Add(0.5 * (2.0 * B + (C - A) * T + (2.0 * A - 5.0 * B + 4.0 * C - D) * T * T + (3.0 * B - A - 3.0 * C + D) * T * T * T));
			}
		}
		Line.Add(P.Last());
		return Line;
	}

	float ToSegment(const FVector2D& At, const FCaveSegment& S)
	{
		const FVector2D Way = S.B - S.A;
		const double T = FMath::Clamp(FVector2D::DotProduct(At - S.A, Way) / FMath::Max(1.0, Way.SizeSquared()), 0.0, 1.0);
		return static_cast<float>(FVector2D::Distance(At, S.A + Way * T));
	}
}

float FCaveRock::Radius() const
{
	return RockRadius[FMath::Min<int32>(Size, 2)] * Scale;
}

void FDailyCaveLayout::Make(const FDailyCaveOrder& Order)
{
	*this = FDailyCaveLayout();
	FRandomStream Rand(Order.Seed);
	bStationInRoom = Order.bStationInRoom;
	NoiseShift = FVector(Rand.FRandRange(0.f, 9000.f), Rand.FRandRange(0.f, 9000.f), 0.f);
	EdgeShift = FVector2D(Rand.FRandRange(0.f, UE_TWO_PI), Rand.FRandRange(0.f, UE_TWO_PI));
	SoilDepth = Order.SoilDepth;
	MiddleFrom = Order.MiddleFrom;
	DeepFrom = Order.DeepFrom;

	FCaveRoom Hall;
	Hall.Kind = ECaveRoom::Hall;
	Hall.Radius = HallRadius;
	Hall.Height = HallHeight;
	Rooms.Add(Hall);

	// ---- the one open corridor: straight out of the elevator, then a few easy turns ----
	const double Rest = Order.LineLength - 850.0;
	const int32 Turns = FMath::Clamp(FMath::RoundToInt(Rest / 950.0), 1, 8);
	const double Most = FMath::Min(800.0, 1950.0 - Order.SoilDepth); // as far aside as the chunks reach
	TArray<FVector2D> Way = { FVector2D(0.0, 0.0), FVector2D(450.0, 0.0), FVector2D(850.0, 0.0) };
	double Y = 0.0;
	double Lean = 0.0;
	for (int32 i = 1; i <= Turns; ++i)
	{
		const double Step = Rest / Turns;
		// Never nearly straight, never steeper than a cart can take
		Lean = Lean * 0.3 + Rand.FRandRange(0.22f, 0.62f) * (Rand.FRand() < 0.5f ? -1.0 : 1.0);
		if (FMath::Abs(Y + Lean * Step) > Most)
		{
			Lean = -Lean;
		}
		Y = FMath::Clamp(Y + Lean * Step, -Most, Most);
		Way.Add(FVector2D(850.0 + i * Step, Y));
	}
	AddCorridor(RoundLine(Way, 8), 215.f, 335.f, true);

	FCaveRoom End;
	End.Kind = ECaveRoom::End;
	End.At = FVector(Way.Last(), FloorZ(Way.Last()));
	End.Radius = 330.f;
	End.Height = 390.f;
	Rooms.Add(End);

	// The block with all of the soil in it
	const double Around = SoilDepth + 75.0;
	BottomX = static_cast<float>(End.At.X);
	BottomDepth = FMath::Max(SoilDepth, FMath::Min(DeepestBottom, LastX - BottomX - End.Radius));
	const double Below = BottomDepth + 75.0;
	SoilMin = FVector2D(SoilFrom - 75.0, End.At.Y - End.Radius - Below);
	SoilMax = FVector2D(End.At.X + End.Radius + Below, End.At.Y + End.Radius + Below);
	for (const FVector& P : Corridors[0].Points)
	{
		SoilMin.Y = FMath::Min(SoilMin.Y, P.Y - Corridors[0].HalfWidth - Around);
		SoilMax.Y = FMath::Max(SoilMax.Y, P.Y + Corridors[0].HalfWidth + Around);
	}

	MakeTrack();
	PlaceBays(Order); // before everything else: the other places keep away from what is open
	PlaceTreasure(Rand);
	PlaceHidden(Rand, Order);
	PlaceRocks(Rand, Order);
	PlaceBeds(Order);
	PlaceFinds(Rand, Order);
	PlaceProps(Rand, Order);
}

int32 FDailyCaveLayout::AddCorridor(const TArray<FVector2D>& Line, float HalfWidth, float Height, bool bMain)
{
	FCaveCorridor C;
	C.HalfWidth = HalfWidth;
	C.Height = Height;
	C.bMain = bMain;
	if (SegmentsOf.Num() == 0)
	{
		SegmentsOf.Add(0);
	}
	for (int32 i = 0; i < Line.Num(); ++i)
	{
		C.Points.Add(FVector(Line[i], FloorZ(Line[i])));
		if (i + 1 < Line.Num())
		{
			FCaveSegment S;
			S.A = Line[i];
			S.B = Line[i + 1];
			S.HalfWidth = HalfWidth;
			S.Height = Height;
			Segments.Add(S);
		}
	}
	SegmentsOf.Add(Segments.Num());
	return Corridors.Add(MoveTemp(C));
}

void FDailyCaveLayout::MakeTrack()
{
	// Even steps along the corridor, then wide bends: as far off its middle as there is room beside the track
	constexpr float Step = 60.f;
	constexpr double MaxOff = 95.0;
	TArray<FVector> Even;
	const TArray<FVector>& Middle = Corridors[0].Points;
	const float Full = LengthOf(Middle);
	for (float Along = 0.f; Along < Full; Along += Step)
	{
		Even.Add(FVector(FVector2D(WalkAlong(Middle, Along, nullptr)), 0.0));
	}
	Even.Add(FVector(FVector2D(Middle.Last()), 0.0));
	Track = Even;
	for (int32 Try = 0; Try < 10; ++Try)
	{
		Track = Even;
		for (int32 Round = 0; Round < 70; ++Round)
		{
			const TArray<FVector> Before = Track;
			for (int32 i = 1; i + 1 < Track.Num(); ++i)
			{
				if (i * Step > 400.f)
				{
					const FVector2D Mean = FVector2D(Before[i - 1] + 2.0 * Before[i] + Before[i + 1]) * 0.25;
					const FVector2D Off = (Mean - FVector2D(Even[i])).GetClampedToMaxSize(MaxOff);
					Track[i].X = Even[i].X + Off.X;
					Track[i].Y = Even[i].Y + Off.Y;
				}
			}
		}
		// Where the cart would scrape along the rock, the way moves over and is smoothed again
		const TArray<int8> Tight = TightPlaces();
		TArray<FVector2D> Move;
		Move.SetNumZeroed(Even.Num());
		bool bMoved = false;
		for (int32 i = 0; i < Tight.Num(); ++i)
		{
			if (Tight[i] == 0)
			{
				continue;
			}
			bMoved = true;
			const FVector2D Way = FVector2D(Track[i + 1] - Track[i - 1]).GetSafeNormal();
			for (int32 k = FMath::Max(8, i - 3); k <= FMath::Min(Even.Num() - 1, i + 3); ++k)
			{
				const FVector2D Push = FVector2D(-Way.Y, Way.X) * -Tight[i] * (26.0 - 5.0 * FMath::Abs(k - i));
				Move[k] = Push.Size() > Move[k].Size() ? Push : Move[k];
			}
		}
		if (!bMoved || Try == 9)
		{
			break;
		}
		for (int32 i = 0; i < Even.Num(); ++i)
		{
			Even[i] += FVector(Move[i], 0.0);
		}
	}
	// G-66: moving over can leave a kink; a last easy round takes it out, as long as the cart still has its room
	for (int32 Round = 0; Round < 14; ++Round)
	{
		const TArray<FVector> Before = Track;
		for (int32 i = 1; i + 1 < Track.Num(); ++i)
		{
			if (i * Step > 400.f)
			{
				Track[i] = (Before[i - 1] + 2.0 * Before[i] + Before[i + 1]) * 0.25;
			}
		}
		if (TightPlaces().ContainsByPredicate([](int8 Side) { return Side != 0; }))
		{
			Track = Before;
			break;
		}
	}
	for (FVector& P : Track)
	{
		// In front of the elevator the rails meet those in its floor
		P.Z = P.X < 460.0 ? 0.0 : FloorZ(FVector2D(P)) - 3.0;
	}
	// The floor of the rock is a little rough; a track is laid evenly
	for (int32 Round = 0; Round < 3; ++Round)
	{
		const TArray<FVector> Before = Track;
		for (int32 i = 1; i + 1 < Track.Num(); ++i)
		{
			if (Track[i].X > 200.0)
			{
				Track[i].Z = (Before[i - 1].Z + 2.0 * Before[i].Z + Before[i + 1].Z) * 0.25;
			}
		}
	}
	TrackLength = LengthOf(Track);
}

FVector FDailyCaveLayout::OnTrack(float Along, FVector* OutDirection) const
{
	return WalkAlong(Track, Along, OutDirection);
}

TArray<int8> FDailyCaveLayout::TightPlaces() const
{
	constexpr double Beside = BesideTrack;
	TArray<int8> Tight;
	Tight.SetNumZeroed(Track.Num());
	for (int32 i = 8; i + 1 < Track.Num(); ++i)
	{
		const FVector2D Way = FVector2D(Track[i + 1] - Track[i - 1]).GetSafeNormal();
		bool bSide[2] = { false, false };
		for (int32 k = 0; k < 2; ++k)
		{
			const FVector2D P = FVector2D(Track[i]) + FVector2D(-Way.Y, Way.X) * (k == 0 ? -Beside : Beside);
			const float Z = FloorZ(P);
			bSide[k] = RockAt(FVector(P, Z + 45.f)) > 0.f || RockAt(FVector(P, Z + 110.f)) > 0.f || RockAt(FVector(P, Z + 170.f)) > 0.f;
		}
		Tight[i] = bSide[0] == bSide[1] ? 0 : (bSide[0] ? -1 : 1);
	}
	return Tight;
}

FVector FDailyCaveLayout::NearestOnTrack(const FVector2D& At) const
{
	FVector Best = Track.Num() ? Track[0] : FVector::ZeroVector;
	for (int32 i = 0; i + 1 < Track.Num(); ++i)
	{
		const FVector2D A(Track[i]);
		const FVector2D Step = FVector2D(Track[i + 1]) - A;
		const double Part = FMath::Clamp(FVector2D::DotProduct(At - A, Step) / FMath::Max(1.0, Step.SizeSquared()), 0.0, 1.0);
		const FVector P = FMath::Lerp(Track[i], Track[i + 1], Part);
		if (FVector2D::DistSquared(FVector2D(P), At) < FVector2D::DistSquared(FVector2D(Best), At))
		{
			Best = P;
		}
	}
	return Best;
}

float FDailyCaveLayout::DepthAt(const FVector2D& At) const
{
	double Best = 1.0e12;
	double Along = 0.0;
	double Before = 0.0;
	for (int32 i = 0; i + 1 < Track.Num(); ++i)
	{
		const FVector2D A(Track[i]);
		const FVector2D Step = FVector2D(Track[i + 1]) - A;
		const double Part = FMath::Clamp(FVector2D::DotProduct(At - A, Step) / FMath::Max(1.0, Step.SizeSquared()), 0.0, 1.0);
		const double Far = FVector2D::DistSquared(A + Step * Part, At);
		const double Length = FVector::Dist(Track[i], Track[i + 1]);
		if (Far < Best)
		{
			Best = Far;
			Along = Before + Length * Part;
		}
		Before += Length;
	}
	return static_cast<float>(Along / FMath::Max(1.0, Before));
}

ECaveZone FDailyCaveLayout::ZoneAt(const FVector2D& At) const
{
	const float Depth = DepthAt(At);
	return Depth < MiddleFrom ? ECaveZone::Entrance : (Depth < DeepFrom ? ECaveZone::Middle : ECaveZone::Deep);
}

bool FDailyCaveLayout::NearTrack(const FVector2D& At, float Distance) const
{
	for (int32 i = 0; i + 1 < Track.Num(); ++i)
	{
		if (FMath::PointDistToSegment(FVector(At, 0.0), FVector(FVector2D(Track[i]), 0.0), FVector(FVector2D(Track[i + 1]), 0.0)) < Distance)
		{
			return true;
		}
	}
	return false;
}

// =====================================================================================================================
// Shape of the rock
// =====================================================================================================================

float FDailyCaveLayout::FloorZ(const FVector2D& At) const
{
	const float X = static_cast<float>(At.X) - SlopeFrom;
	// The fall begins softly behind the hall
	const float Fall = X <= 0.f ? 0.f : (X < 300.f ? X * X / 600.f : X - 150.f);
	const float Out = FMath::SmoothStep(HallRadius + 20.f, HallRadius + 420.f, static_cast<float>(At.Size()));
	return -CaveSlope * Fall + Out * 22.f * (CaveWaves(FVector(At, 0.0) + NoiseShift, 520.f) - 0.5f);
}

float FDailyCaveLayout::SoilEdge(const FVector2D& At) const
{
	// A band along the main corridor and round its end, with an uneven border
	const float Uneven = 32.f * FMath::Sin(static_cast<float>(At.X) / 430.f + static_cast<float>(EdgeShift.X)) + 32.f * FMath::Sin(static_cast<float>(At.Y) / 370.f + static_cast<float>(EdgeShift.Y));
	const float Depth = FMath::Lerp(SoilDepth, BottomDepth, FMath::SmoothStep(BottomX - 400.f, BottomX + 400.f, static_cast<float>(At.X)));
	return FMath::Max(DistanceTo(At, SegmentsOf[1], FMath::Min(2, Rooms.Num())) - Depth - Uneven, SoilFrom + Uneven - static_cast<float>(At.X));
}

float FDailyCaveLayout::PlaceDistance(int32 Place, const FVector2D& At) const
{
	const FCavePlace& P = Places[Place];
	if (P.Room != INDEX_NONE)
	{
		return static_cast<float>(FVector2D::Distance(At, FVector2D(Rooms[P.Room].At))) - Rooms[P.Room].Radius;
	}
	float Near = 1.0e6f;
	for (int32 i = SegmentsOf[P.Corridor]; i < SegmentsOf[P.Corridor + 1]; ++i)
	{
		Near = FMath::Min(Near, ToSegment(At, Segments[i]) - Segments[i].HalfWidth);
	}
	return Near;
}

FVector FDailyCaveLayout::PlaceMiddle(int32 Place) const
{
	const FCavePlace& P = Places[Place];
	return P.Room != INDEX_NONE ? Rooms[P.Room].At : Corridors[P.Corridor].Points[Corridors[P.Corridor].Points.Num() / 2];
}

float FDailyCaveLayout::OpenDistance(const FVector2D& At, bool bHiddenToo) const
{
	return bHiddenToo ? DistanceTo(At, Segments.Num(), Rooms.Num()) : DistanceTo(At, SegmentsOf[1], FMath::Min(2 + Bays.Num(), Rooms.Num()));
}

float FDailyCaveLayout::DistanceTo(const FVector2D& At, int32 LastSegment, int32 LastRoom) const
{
	float Near = 1.0e6f;
	for (int32 i = 0; i < LastSegment; ++i)
	{
		const FCaveSegment& S = Segments[i];
		// Most pieces of a long corridor are too far off to matter
		if (FMath::Max3(S.A.X - At.X, At.X - S.B.X, 0.0) < Near + S.HalfWidth || S.B.X < S.A.X)
		{
			Near = FMath::Min(Near, ToSegment(At, S) - S.HalfWidth);
		}
	}
	for (int32 i = 0; i < LastRoom; ++i)
	{
		Near = FMath::Min(Near, static_cast<float>(FVector2D::Distance(At, FVector2D(Rooms[i].At))) - Rooms[i].Radius);
	}
	return Near;
}

bool FDailyCaveLayout::InBay(const FVector2D& At, float Beside) const
{
	for (int32 i = 2; i < 2 + Bays.Num(); ++i)
	{
		if (FVector2D::Distance(At, FVector2D(Rooms[i].At)) < Rooms[i].Radius + Beside)
		{
			return true;
		}
	}
	return false;
}

void FDailyCaveLayout::PlaceBays(const FDailyCaveOrder& Order)
{
	constexpr float Radius = 230.f;
	constexpr double Off = 312.0;      // its middle from the middle of the corridor
	constexpr double StoneOff = 452.0; // the stone's
	FRandomStream Rand(Order.Seed ^ 0x354354); // of its own: the rest of the day's plan has its own numbers
	const TArray<FVector>& Line = Corridors[0].Points;
	const float Length = LengthOf(Line);
	const int32 Count = FMath::Clamp(Order.HardStones, 0, 4);
	for (int32 i = 0; i < Count; ++i)
	{
		const float Middle = Count == 1 ? 0.45f : FMath::Lerp(0.30f, 0.78f, static_cast<float>(i) / (Count - 1));
		for (int32 Try = 0; Try < 40; ++Try)
		{
			const float Along = Length * FMath::Clamp(Middle + Rand.FRandRange(-0.05f, 0.05f) * (1.f + Try * 0.08f), 0.24f, 0.86f);
			FVector Way;
			const FVector2D On(WalkAlong(Line, Along, &Way));
			FVector2D Across = FVector2D(-Way.Y, Way.X).GetSafeNormal();
			if (FVector2D::Distance(On + Across * Off, FVector2D(NearestOnTrack(On + Across * Off))) < FVector2D::Distance(On - Across * Off, FVector2D(NearestOnTrack(On - Across * Off))))
			{
				Across = -Across;
			}
			const FVector2D At = On + Across * Off, Foot = On + Across * StoneOff;
			if (At.Size() < HallRadius + Radius + 150.0 || FVector2D::Distance(At, FVector2D(Rooms[1].At)) < Rooms[1].Radius + Radius + 120.0
				|| InBay(At, Radius + 200.f) || DistanceTo(Foot, SegmentsOf[1], 2) < 190.f || NearTrack(At, 235.f))
			{
				continue; // in a bend the corridor comes round again
			}
			FCaveRoom Bay;
			Bay.Kind = ECaveRoom::Bay;
			Bay.At = FVector(At, FloorZ(At));
			Bay.Radius = Radius;
			Bay.Height = 325.f;
			Bay.Yaw = static_cast<float>(FMath::RadiansToDegrees(FMath::Atan2(-Across.Y, -Across.X)));
			const FQuat Out = FRotator(0.f, Bay.Yaw, 0.f).Quaternion();
			const FVector2D Aside(-Across.Y, Across.X);
			const FVector2D Waits = On + Across * 330.0 + Aside * 135.0;
			Rooms.Insert(Bay, 2 + Bays.Num());
			Bays.Add({ FTransform(Out, FVector(Foot, FloorZ(Foot) - 3.f)), FTransform(FRotator(0.f, Bay.Yaw + 155.f, 0.f), FVector(Waits, FloorZ(Waits))) });
			break;
		}
	}
}

void FDailyCaveLayout::Gather(const FBox2D& Area, TArray<int32>& OutSegments, TArray<int32>& OutRooms) const
{
	OutSegments.Reset();
	OutRooms.Reset();
	constexpr float Reach = 190.f;
	for (int32 i = 0; i < Segments.Num(); ++i)
	{
		FBox2D Box(ForceInit);
		Box += Segments[i].A;
		Box += Segments[i].B;
		if (Box.ExpandBy(Segments[i].HalfWidth + Reach).Intersect(Area))
		{
			OutSegments.Add(i);
		}
	}
	for (int32 i = 0; i < Rooms.Num(); ++i)
	{
		if (FBox2D(FVector2D(Rooms[i].At), FVector2D(Rooms[i].At)).ExpandBy(Rooms[i].Radius + Reach).Intersect(Area))
		{
			OutRooms.Add(i);
		}
	}
}

float FDailyCaveLayout::StationRockAt(const FVector& P) const
{
	const float X = static_cast<float>(P.X);
	const float Y = static_cast<float>(P.Y);
	const float Z = static_cast<float>(P.Z);
	auto Plan = [X, Y](float MidX, float HalfX, float HalfY, float Corner)
	{
		const FVector2f Q(FMath::Abs(X - MidX) - (HalfX - Corner), FMath::Abs(Y) - (HalfY - Corner));
		return FVector2f(FMath::Max(Q.X, 0.f), FMath::Max(Q.Y, 0.f)).Size() + FMath::Min(FMath::Max(Q.X, Q.Y), 0.f) - Corner;
	};
	const FVector N = P + FVector(371.0, 1190.0, 0.0); // the same rock every day
	const float Rough = 34.f * CaveWaves(N, 135.f) + 15.f * CaveWaves(N, 47.f);
	// The shaft leaves the ceiling of the hall and ends in the station
	const float Shaft = FMath::Max3(Plan(0.f, 208.f, 340.f, 60.f) - 0.6f * Rough, 330.f - Z, Z - (StationZ + 505.f)); // room for somebody on the cage's roof
	if (bStationInRoom)
	{
		return Shaft;
	}
	// The station: a long vault; the planks of its deck hide the floor
	const float Up = Z - (StationZ - 14.f);
	const float Side = Plan(225.f, 465.f, 385.f, 230.f) + 385.f;
	const float Vault = CavePassage(Side, Up, 385.f, StationHeight, 210.f) - Rough * FMath::SmoothStep(5.f, 90.f, Up);
	return FMath::Min(Shaft, FMath::Max(Vault, -Up));
}

void FDailyCaveLayout::MakeColumn(const FVector2D& At, const TArray<int32>& NearSegments, const TArray<int32>& NearRooms, TConstArrayView<FCaveDig> Digs, FCaveColumn& Out) const
{
	constexpr float Reach = 130.f;
	Out.At = At;
	Out.Floor = FloorZ(At);
	Out.Edge = SoilEdge(At);
	Out.bStation = At.X > -450.0 && At.X < 900.0 && FMath::Abs(At.Y) < 600.0;
	Out.Open.Reset();
	for (const int32 i : NearSegments)
	{
		const FCaveSegment& S = Segments[i];
		const float Side = ToSegment(At, S);
		if (Side < S.HalfWidth + Reach)
		{
			// The pieces of one corridor are one wall
			FCaveColumn::FOpen* Same = Out.Open.FindByPredicate([&S](const FCaveColumn::FOpen& O) { return O.HalfWidth == S.HalfWidth && O.Height == S.Height; });
			if (Same)
			{
				Same->Side = FMath::Min(Same->Side, Side);
			}
			else
			{
				Out.Open.Add({ Side, S.HalfWidth, S.Height, FMath::Min(S.HalfWidth * 0.75f, 110.f) });
			}
		}
	}
	for (const int32 i : NearRooms)
	{
		const FCaveRoom& R = Rooms[i];
		const float Side = static_cast<float>(FVector2D::Distance(At, FVector2D(R.At)));
		if (Side < R.Radius + Reach)
		{
			Out.Open.Add({ Side, R.Radius, R.Height, FMath::Min(R.Radius * 0.7f, 230.f) });
		}
	}
	float Near = 1.0e8f;
	Out.Dig = 1000.f;
	const FVector2f F(At);
	for (const FCaveDig& D : Digs)
	{
		Near = FMath::Square(F.X - D.X) + FMath::Square(F.Y - D.Y);
		if (Near < FMath::Square(D.Z + Out.Dig))
		{
			Out.Dig = FMath::Min(Out.Dig, FMath::Sqrt(Near) - D.Z);
		}
	}
}

float FDailyCaveLayout::RockIn(const FCaveColumn& Column, float Z, bool* OutCut) const
{
	constexpr float Solid = 400.f;
	const FVector P(Column.At, Z);
	const float Station = Column.bStation && Z > 300.f ? StationRockAt(P) : Solid;
	const float Up = Z - Column.Floor;
	if (OutCut)
	{
		*OutCut = false;
	}
	if (Column.Open.Num() == 0 && Column.Dig > 120.f)
	{
		return Station;
	}
	float Wall = Solid;
	for (const FCaveColumn::FOpen& O : Column.Open)
	{
		Wall = SoftMin(Wall, CavePassage(O.Side, Up, O.HalfWidth, O.Height, O.Corner), 60.f);
	}
	// Walls and ceiling are rough outwards only, so the passages never get narrower than planned; the floor stays walkable
	const FVector N = P + NoiseShift;
	const float Coarse = CaveWaves(N, 135.f);
	const float Fine = CaveWaves(N, 47.f);
	const float WallPart = FMath::SmoothStep(5.f, 90.f, Up);
	float Air = Wall - (46.f * Coarse + 15.f * Fine) * WallPart;
	if (Column.Dig < 120.f)
	{
		// The pick leaves smaller hollows, and it never gets into the black rock round the soil or over it
		constexpr float Half = 90.f;
		const float Cut = FMath::Max(CavePassage(Column.Dig + Half, Up, Half, DigHeight, 80.f) - (13.f * Coarse + 11.f * Fine) * WallPart, Column.Edge - 10.f * Fine);
		if (OutCut)
		{
			*OutCut = Cut < Air;
		}
		Air = SoftMin(Air, Cut, 36.f);
	}
	return FMath::Min(Station, FMath::Max(Air, -(Up + 8.f * CaveWaves(N, 95.f))));
}

float FDailyCaveLayout::RockAt(const FVector& P) const
{
	TArray<int32> S, R;
	const FVector2D At(P);
	Gather(FBox2D(At, At), S, R);
	FCaveColumn Column;
	MakeColumn(At, S, R, {}, Column);
	return RockIn(Column, static_cast<float>(P.Z));
}

float FDailyCaveLayout::SoilPart(const FCaveColumn& Column, float Z) const
{
	const float Up = Z - Column.Floor;
	const float Ragged = 30.f * CaveWaves(FVector(Column.At, Z) + NoiseShift, 60.f) - 15.f;
	return FMath::SmoothStep(4.f, 16.f, Up) * (1.f - FMath::SmoothStep(DigHeight - 34.f, DigHeight - 8.f, Up + 0.6f * Ragged)) * (1.f - FMath::SmoothStep(-16.f, 6.f, Column.Edge + 0.4f * Ragged));
}

float FDailyCaveLayout::CeilingAt(const FVector& Floor) const
{
	TArray<int32> S, R;
	const FVector2D At(Floor);
	Gather(FBox2D(At, At), S, R);
	FCaveColumn Column;
	MakeColumn(At, S, R, {}, Column);
	float Z = static_cast<float>(Floor.Z) + 60.f;
	while (Z < Floor.Z + 620.f && RockIn(Column, Z) < 0.f)
	{
		Z += 6.f;
	}
	return Z;
}

// =====================================================================================================================
// What lies in the soil
// =====================================================================================================================

void FDailyCaveLayout::PlaceTreasure(FRandomStream& Rand)
{
	// Before everything else, so that it always finds its place: straight on or a little aside behind the far end
	FVector Way;
	OnTrack(TrackLength, &Way);
	const float Ahead = FMath::Atan2(static_cast<float>(Way.Y), static_cast<float>(Way.X));
	for (int32 Try = 0; Try < 600; ++Try)
	{
		FCaveRoom Room;
		Room.Kind = ECaveRoom::Treasure;
		Room.Radius = Try < 400 ? 205.f : 170.f;
		const float Aside = Try < 200 ? 0.75f : 1.2f;
		const float Angle = FMath::Clamp(Ahead + Rand.FRandRange(-Aside, Aside), -1.2f, 1.2f);
		const float Soil = Try < 300 ? Rand.FRandRange(260.f, 420.f) : Rand.FRandRange(130.f, 260.f);
		const FVector2D At = FVector2D(Rooms[1].At) + FVector2D(FMath::Cos(Angle), FMath::Sin(Angle)) * (Rooms[1].Radius + Soil + Room.Radius);
		if (SoilEdge(At) > -(Room.Radius + 50.f) || OpenDistance(At) < Room.Radius + 110.f)
		{
			continue;
		}
		Room.At = FVector(At, FloorZ(At));
		Room.Height = 330.f;
		Room.Yaw = FMath::RadiansToDegrees(Angle); // its far wall lies ahead of whoever digs in
		FCavePlace Place;
		Place.Room = Rooms.Add(Room);
		Places.Add(Place);
		return;
	}
}

void FDailyCaveLayout::PlaceHidden(FRandomStream& Rand, const FDailyCaveOrder& Order)
{
	auto Anywhere = [&]() { return FVector2D(Rand.FRandRange(static_cast<float>(SoilMin.X), static_cast<float>(SoilMax.X)), Rand.FRandRange(static_cast<float>(SoilMin.Y), static_cast<float>(SoilMax.Y))); };

	// ---- closed corridors: from inside one it is a long walk, and one digs on from there ----
	constexpr float WayHalf = 125.f;
	int32 Ways = 0;
	for (int32 Try = 0; Try < 6000 && Ways < Order.ClosedWays; ++Try)
	{
		TArray<FVector2D> Line;
		FVector2D At = Anywhere();
		float Angle = Rand.FRandRange(0.f, UE_TWO_PI);
		const float Bend = Rand.FRandRange(-0.25f, 0.25f);
		// The first tries want a long one; a small block of soil has to do with a shorter one
		const int32 Wanted = Try < 2500 ? Rand.RandRange(5, 6) : (Try < 4500 ? 4 : 3);
		while (Line.Num() < Wanted && SoilEdge(At) < -(WayHalf + 85.f) && OpenDistance(At) > WayHalf + 200.f)
		{
			Line.Add(At);
			Angle += Bend + Rand.FRandRange(-0.18f, 0.18f);
			At += FVector2D(FMath::Cos(Angle), FMath::Sin(Angle)) * 260.0;
		}
		if (Try >= 3000)
		{
			// G-66: where the soil is a narrow band there is only room for one that goes beside the main corridor
			Line.Reset();
			const float Length = LengthOf(Corridors[0].Points);
			const float From = Rand.FRandRange(SoilFrom + 200.f, Length - 260.f * Wanted);
			const float Out = Corridors[0].HalfWidth + WayHalf + Rand.FRandRange(150.f, FMath::Max(151.f, SoilDepth - 2.f * WayHalf - 60.f));
			const float Side = Rand.FRand() < 0.5f ? -1.f : 1.f;
			for (int32 i = 0; i < Wanted; ++i)
			{
				FVector Way;
				const FVector2D P(WalkAlong(Corridors[0].Points, From + 260.f * i, &Way));
				Line.Add(P + FVector2D(-Way.Y, Way.X).GetSafeNormal() * Side * Out);
			}
		}
		if (Line.Num() < Wanted)
		{
			continue;
		}
		const float Clear = Try < 3000 ? 185.f : 140.f;
		const TArray<FVector2D> Round = RoundLine(Line, 4);
		if (Round.ContainsByPredicate([&](const FVector2D& P) { return OpenDistance(P) < WayHalf + Clear || SoilEdge(P) > -(WayHalf + (Try < 3000 ? 60.f : 25.f)) || ZoneAt(P) == ECaveZone::Entrance; }))
		{
			continue;
		}
		FCavePlace Place;
		Place.Corridor = AddCorridor(Round, WayHalf, 285.f, false);
		Places.Add(Place);
		++Ways;
	}

	// ---- hidden rooms and gas pockets ----
	// G-227: the first one lies half way, further ones with stones in them deep in; none at the entrance
	bool bFirst = true;
	for (const ECaveRoom Kind : Order.HiddenRooms)
	{
		const bool bHalfWay = !IsGasRoom(Kind) && bFirst;
		bFirst &= !bHalfWay;
		for (int32 Try = 0; Try < 6000; ++Try)
		{
			FCaveRoom Room;
			Room.Kind = Kind;
			Room.Radius = Try < 3000 ? Rand.FRandRange(165.f, 215.f) : 150.f; // a small block of soil may only have room for a small one
			const FVector2D At = Anywhere();
			// Later tries come nearer to the other places, never so near that the wall between them is thin
			if (SoilEdge(At) > -(Room.Radius + 60.f) || OpenDistance(At) < Room.Radius + (Try < 1800 ? 185.f : 110.f))
			{
				continue;
			}
			const ECaveZone Zone = ZoneAt(At);
			if (Zone == ECaveZone::Entrance || (Try < 4000 && (bHalfWay ? Zone != ECaveZone::Middle : Kind == ECaveRoom::Loot && Zone != ECaveZone::Deep)))
			{
				continue;
			}
			Room.At = FVector(At, FloorZ(At));
			Room.Height = Rand.FRandRange(300.f, 345.f);
			Room.Yaw = Rand.FRandRange(0.f, 360.f);
			FCavePlace Place;
			Place.Room = Rooms.Add(Room);
			Places.Add(Place);
			break;
		}
	}
}

bool FDailyCaveLayout::RockNear(const FVector2D& At, float Distance) const
{
	return Rocks.ContainsByPredicate([&](const FCaveRock& R) { return !R.bLoose && FVector2D::Distance(At, FVector2D(R.At)) < Distance + R.Radius(); });
}

void FDailyCaveLayout::PlaceRocks(FRandomStream& Rand, const FDailyCaveOrder& Order)
{
	int32 EntranceLeft = Order.EntranceStone;
	auto Put = [&](const FVector2D& At, uint8 Size, float Scale, float Gap)
	{
		// G-227: the entrance has only a part of the day's stone
		const bool bEntrance = ZoneAt(At) == ECaveZone::Entrance;
		while (bEntrance && Size > 0 && Order.StoneBySize[Size] > EntranceLeft)
		{
			--Size;
		}
		if (bEntrance && Order.StoneBySize[Size] > EntranceLeft)
		{
			return false;
		}
		FCaveRock Rock;
		Rock.Scale = Scale;
		Rock.Size = Size;
		const float Radius = Rock.Radius();
		if (At.Size() < HallRadius + 60.f + Radius || RockNear(At, Radius + Gap) || NearTrack(At, BesideTrack + Radius) || InBay(At, Radius + 30.f))
		{
			return false; // the hall and the track stay free
		}
		Rock.At = FVector(At, FloorZ(At) - 4.f);
		Rock.Yaw = Rand.FRandRange(0.f, 360.f);
		Rock.Variant = static_cast<uint8>(Rand.RandRange(0, 1));
		Rocks.Add(Rock);
		EntranceLeft -= bEntrance ? Order.StoneBySize[Size] : 0;
		return true;
	};
	auto AnySize = [&Rand]()
	{
		const float Q = Rand.FRand();
		return static_cast<uint8>(Q < 0.5f ? 0 : (Q < 0.85f ? 1 : 2));
	};

	// 1. Some look out of the walls of the main corridor: there is always something to begin with
	const FCaveCorridor& Main = Corridors[0];
	const float Length = LengthOf(Main.Points);
	for (float Along = HallRadius + 170.f; Along < Length - 260.f; Along += Rand.FRandRange(380.f, 600.f))
	{
		FVector Way;
		const FVector P = WalkAlong(Main.Points, Along, &Way);
		const float Side = Rand.FRand() < 0.5f ? -1.f : 1.f;
		const uint8 Size = AnySize();
		Put(FVector2D(P) + FVector2D(-Way.Y, Way.X).GetSafeNormal() * Side * (Main.HalfWidth + RockRadius[Size] * 0.3f), Size, Rand.FRandRange(0.88f, 1.1f), 40.f);
	}
	for (int32 i = 0; i < 3; ++i)
	{
		const float Angle = Rand.FRandRange(0.f, UE_TWO_PI);
		const uint8 Size = i == 0 ? 2 : 1;
		Put(FVector2D(Rooms[1].At) + FVector2D(FMath::Cos(Angle), FMath::Sin(Angle)) * (Rooms[1].Radius - RockRadius[Size] * 0.4), Size, Rand.FRandRange(0.88f, 1.1f), 10.f);
	}

	// 2. The treasure room: stones side by side
	for (const FCaveRoom& Room : Rooms)
	{
		if (Room.Kind == ECaveRoom::Loot || Room.Kind == ECaveRoom::Treasure)
		{
			for (int32 i = 0; i < 5; ++i)
			{
				if (Room.Kind == ECaveRoom::Treasure && (i == 2 || i == 3))
				{
					continue; // G-227: the side one digs in from; the prize must get out there
				}
				const float Angle = FMath::DegreesToRadians(Room.Yaw + 72.f * i);
				const uint8 Size = i % 5 == 0 ? 2 : (i < 3 ? 1 : 0);
				Put(FVector2D(Room.At) + FVector2D(FMath::Cos(Angle), FMath::Sin(Angle)) * (Room.Radius - RockRadius[Size] * 0.35), Size, Rand.FRandRange(0.85f, 1.05f), -12.f);
			}
		}
	}

	// 3. In the soil, seen only by who digs there
	int32 Buried = 0;
	for (int32 Try = 0; Try < 9000 && Buried < Order.BuriedRocks; ++Try)
	{
		const FVector2D At(Rand.FRandRange(static_cast<float>(SoilMin.X), static_cast<float>(SoilMax.X)), Rand.FRandRange(static_cast<float>(SoilMin.Y), static_cast<float>(SoilMax.Y)));
		const uint8 Size = AnySize();
		if (SoilEdge(At) < -(RockRadius[Size] + 20.f) && OpenDistance(At) > RockRadius[Size] + 65.f && Put(At, Size, Rand.FRandRange(0.85f, 1.05f), 45.f))
		{
			++Buried;
		}
	}
	NumFixedRocks = Rocks.Num();

	// 4. Loose stones over the main corridor, for a day that shakes
	for (int32 Try = 0; Try < Order.LooseStones * 8 && Rocks.Num() - NumFixedRocks < Order.LooseStones; ++Try)
	{
		FVector Way;
		const FVector P = WalkAlong(Main.Points, Rand.FRandRange(HallRadius + 150.f, Length), &Way);
		const float Side = (Rand.FRand() < 0.5f ? -1.f : 1.f) * Rand.FRandRange(125.f, 185.f);
		const FVector2D At = FVector2D(P) + FVector2D(-Way.Y, Way.X).GetSafeNormal() * Side;
		const bool bClear = !Rocks.ContainsByPredicate([&At](const FCaveRock& R) { return R.bLoose && FVector2D::Distance(At, FVector2D(R.At)) < 90.0; });
		if (bClear && ZoneAt(At) != ECaveZone::Entrance && Put(At, 0, Rand.FRandRange(0.7f, 0.95f), 8.f))
		{
			Rocks.Last().bLoose = true;
			Rocks.Last().CeilingZ = CeilingAt(Rocks.Last().At);
		}
	}
}

void FDailyCaveLayout::PlaceBeds(const FDailyCaveOrder& Order)
{
	FRandomStream Luck(Order.Seed ^ 0x2f3b71); // of its own: other odds do not move a single stone
	auto IsPeel = [&Order](uint8 Bed) { return Order.Beds.IsValidIndex(Bed) && Order.Beds[Bed].bPeel; };
	auto InRoomOf = [this](const FCaveRock& R, ECaveRoom Kind)
	{
		return Rooms.ContainsByPredicate([&R, Kind](const FCaveRoom& Room) { return Room.Kind == Kind && FVector2D::Distance(FVector2D(Room.At), FVector2D(R.At)) < Room.Radius + 30.f; });
	};
	for (FCaveRock& R : Rocks)
	{
		const ECaveZone Zone = ZoneAt(FVector2D(R.At));
		const float More = InRoomOf(R, ECaveRoom::Loot) || InRoomOf(R, ECaveRoom::Treasure) ? Order.RichRoom : 1.f;
		float Roll = Luck.FRand() * 100.f;
		for (int32 i = 0; i < Order.Beds.Num(); ++i)
		{
			// Crystals need a stone with veins; at the entrance only small stones ever hold something
			if (Order.Beds[i].bPeel ? R.Size == 0 || Zone != ECaveZone::Deep : Zone == ECaveZone::Entrance && R.Size > 0)
			{
				continue;
			}
			Roll -= Order.Beds[i].Percent[static_cast<int32>(Zone)] * More;
			if (Roll < 0.f)
			{
				R.Bed = static_cast<uint8>(i);
				break;
			}
		}
	}

	// Every day one crystal looks out of the wall of the deep corridor, and one stands in the last room
	float All = 0.f;
	for (const FCaveBedOdds& Bed : Order.Beds)
	{
		All += Bed.bPeel ? Bed.Percent[2] : 0.f;
	}
	if (All <= 0.f)
	{
		return;
	}
	for (const bool bLastRoom : { false, true })
	{
		TArray<int32> Choices;
		bool bHas = false;
		for (int32 i = 0; i < NumFixedRocks; ++i)
		{
			const FCaveRock& R = Rocks[i];
			if (R.Size > 0 && ZoneAt(FVector2D(R.At)) == ECaveZone::Deep && (bLastRoom ? InRoomOf(R, ECaveRoom::Treasure) : OpenDistance(FVector2D(R.At), false) < 0.5f * R.Radius()))
			{
				Choices.Add(i);
				bHas |= IsPeel(R.Bed);
			}
		}
		if (bHas || Choices.Num() == 0)
		{
			continue;
		}
		float Roll = Luck.FRand() * All;
		uint8 Bed = FCaveRock::Plain;
		for (int32 i = 0; i < Order.Beds.Num() && Roll >= 0.f; ++i)
		{
			if (Order.Beds[i].bPeel && Order.Beds[i].Percent[2] > 0.f)
			{
				Roll -= Order.Beds[i].Percent[2];
				Bed = static_cast<uint8>(i);
			}
		}
		Rocks[Choices[Luck.RandRange(0, Choices.Num() - 1)]].Bed = Bed;
	}
}

void FDailyCaveLayout::PlaceFinds(FRandomStream& Rand, const FDailyCaveOrder& Order)
{
	for (int32 Try = 0; Try < 5000 && Finds.Num() < Order.BuriedFinds; ++Try)
	{
		const FVector2D At(Rand.FRandRange(static_cast<float>(SoilMin.X), static_cast<float>(SoilMax.X)), Rand.FRandRange(static_cast<float>(SoilMin.Y), static_cast<float>(SoilMax.Y)));
		// G-227: absurd things lie half way, neither at the entrance nor deep in
		if (SoilEdge(At) < -100.f && OpenDistance(At) > 170.f && ZoneAt(At) == ECaveZone::Middle && !RockNear(At, 60.f) && !Finds.ContainsByPredicate([&At](const FVector& F) { return FVector2D::Distance(At, FVector2D(F)) < 500.0; }))
		{
			Finds.Add(FVector(At, FloorZ(At)));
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
	constexpr float FirstRail = 245.f; // the cage has its own up to x = 170
	for (float From = FirstRail - RailLength * 0.5f; From < TrackLength - 150.f;)
	{
		// Bends are laid in half pieces, so the rails do not break off at the joints
		const FVector A = OnTrack(From);
		const FVector B = OnTrack(From + RailLength * 0.5f);
		const FVector C = OnTrack(From + RailLength);
		const bool bBend = FVector2D::DotProduct(FVector2D(B - A).GetSafeNormal(), FVector2D(C - B).GetSafeNormal()) < 0.9975;
		const FVector End = bBend ? B : C;
		// Halves overlap a little more: the outer rail has the longer way
		AddProp(ECaveProp::Rail, FTransform(AlongYaw((End - A).GetSafeNormal()), (A + End) * 0.5 + FVector(0.0, 0.0, 1.0), FVector(bBend ? 0.54 : 1.0, 1.0, 1.0)));
		From += bBend ? RailLength * 0.5f : RailLength;
	}

	// ---- timber and lanterns of the main corridor ----
	auto AddLamp = [this](const FVector& At, bool bBlue, int32 Place)
	{
		AddProp(bBlue ? ECaveProp::BlueLamp : ECaveProp::Lamp, FTransform(At));
		Lights.Add({ At - FVector(0.0, 0.0, 46.0), bBlue ? ELight::Blue : ELight::Lantern, Place });
	};
	int32 Frame = 0;
	for (float Along = HallRadius + 130.f; Along < TrackLength - 60.f; Along += FMath::Max(300.f, Order.TimberEveryCm) * Rand.FRandRange(0.85f, 1.15f))
	{
		FVector Way;
		const FVector P = OnTrack(Along, &Way);
		if (FVector::Dist2D(Rooms[1].At, P) < Rooms[1].Radius + 25.f)
		{
			continue; // the frames fit the corridor only
		}
		if (const FVector2D Post = FVector2D(-Way.Y, Way.X).GetSafeNormal() * 187.0; InBay(FVector2D(P) + Post, 25.f) || InBay(FVector2D(P) - Post, 25.f))
		{
			continue; // G-354: a post would stand in the mouth of a bay
		}
		AddProp(ECaveProp::Arch, FTransform(AlongYaw(FVector(Way.X, Way.Y, 0.0).GetSafeNormal()), P, FVector(0.8f, 0.63f, 0.80f)));
		++Frame;
		if (ZoneAt(FVector2D(P)) == ECaveZone::Entrance)
		{
			if (Frame % 2 == 1)
			{
				AddLamp(P + FVector(0.0, 0.0, 292.0), false, INDEX_NONE);
			}
			continue;
		}
		// G-227: further in only old lanterns still burn, faint, on one post of each frame: they draw one on into the dark
		const FVector Across = FVector(-Way.Y, Way.X, 0.0).GetSafeNormal();
		for (const float Side : { Frame % 2 == 0 ? 1.f : -1.f, Frame % 2 == 0 ? -1.f : 1.f })
		{
			const FVector Hook = P + Across * (Side * 187.f) + FVector(0.0, 0.0, 212.0); // the inner face of the post
			if (RockAt(Hook - Across * (Side * 20.f) - FVector(0.0, 0.0, 25.0)) < 0.f && !RockNear(FVector2D(Hook), 10.f))
			{
				WallLanterns.Add(FTransform((-Across * Side).Rotation(), Hook));
				Lights.Add({ Hook - Across * (Side * 34.f) - FVector(0.0, 0.0, 30.0), ELight::Old, INDEX_NONE });
				break;
			}
		}
	}

	// ---- hall: two lanterns, a lever beside the track, some freight ----
	for (const FVector2D& Corner : { FVector2D(-290.0, 290.0), FVector2D(290.0, -290.0) })
	{
		AddLamp(FVector(Corner, FMath::Min(CeilingAt(FVector(Corner, 0.0)) + 4.f, 440.f)), false, INDEX_NONE);
	}
	{
		FVector Way;
		const FVector P = OnTrack(630.f, &Way);
		AddProp(ECaveProp::Lever, FTransform(AlongYaw(FVector(Way.X, Way.Y, 0.0).GetSafeNormal()), P + FVector(-Way.Y, Way.X, 0.0) * 135.0));
		AddProp(ECaveProp::Crates, FTransform(FRotator(0.f, 20.f, 0.f), FVector(-395.f, 170.f, -4.f)));
		AddProp(ECaveProp::Sacks, FTransform(FRotator(0.f, 65.f, 0.f), FVector(-400.f, -150.f, -4.f)));
	}

	// ---- upper station: lanterns, freight, and a post for the call lever on both floors ----
	if (bStationInRoom)
	{
		// From the beam of the front one of the two timber frames that carry the winch
		AddLamp(FVector(100.0, -240.0, StationZ + 416.f), false, INDEX_NONE);
		AddLamp(FVector(100.0, 240.0, StationZ + 416.f), false, INDEX_NONE);
	}
	else
	{
		for (const FVector2D& At : { FVector2D(300.0, -235.0), FVector2D(300.0, 235.0), FVector2D(560.0, 0.0) })
		{
			AddLamp(FVector(At, StationZ + 335.f), false, INDEX_NONE);
		}
	}
	AddProp(ECaveProp::Crates, FTransform(FRotator(0.f, 200.f, 0.f), FVector(560.f, -215.f, StationZ + 8.f)));
	AddProp(ECaveProp::Sacks, FTransform(FRotator(0.f, 20.f, 0.f), FVector(420.f, -270.f, StationZ + 8.f)));
	AddProp(ECaveProp::Post, FTransform(FRotator::ZeroRotator, CallPost + FVector(0.0, 0.0, 78.0), FVector(1.f, 1.f, 0.82f)));
	AddProp(ECaveProp::Post, FTransform(FRotator::ZeroRotator, CallPost + FVector(0.0, 0.0, StationZ + 78.0), FVector(1.f, 1.f, 0.82f)));

	// ---- end of the main corridor ----
	{
		const FCaveRoom& Room = Rooms[1];
		FVector Way;
		OnTrack(TrackLength, &Way);
		const float Ahead = FMath::RadiansToDegrees(FMath::Atan2(static_cast<float>(Way.Y), static_cast<float>(Way.X)));
		auto Round = [&](float Angle, float Out)
		{
			const FVector2D P = FVector2D(Room.At) + FVector2D(FRotator(0.f, Ahead + Angle, 0.f).Vector()) * (Room.Radius - Out);
			return FVector(P, FloorZ(P) - 3.f);
		};
		const FVector Post = Round(78.f, 55.f);
		const float Yaw = Ahead + 78.f + 180.f; // its arm points into the room
		AddProp(ECaveProp::LanternPost, FTransform(FRotator(0.f, Yaw, 0.f), Post));
		Lights.Add({ Post + FRotator(0.f, Yaw, 0.f).RotateVector(FVector(46.0, 0.0, 180.0)), ELight::Lantern, INDEX_NONE });
		for (const float Angle : { -70.f, 12.f })
		{
			const FVector At = Round(Angle, 40.f);
			if (!RockNear(FVector2D(At), 60.f))
			{
				AddProp(Angle < 0.f ? ECaveProp::Crates : ECaveProp::Sacks, FTransform(FRotator(0.f, Rand.FRandRange(0.f, 360.f), 0.f), At, FVector(0.9f)));
			}
		}
	}

	// ---- G-354: a lantern beside each hard stone ----
	for (const FCaveBay& Bay : Bays)
	{
		const FTransform Post(FRotator(0.f, 60.f, 0.f), FVector(62.0, -172.0, 0.0));
		FTransform At = Post * Bay.Stone;
		At.SetLocation(FVector(FVector2D(At.GetLocation()), FloorZ(FVector2D(At.GetLocation())) - 3.f));
		AddProp(ECaveProp::LanternPost, At);
		Lights.Add({ At.TransformPosition(FVector(46.0, 0.0, 180.0)), ELight::Lantern, INDEX_NONE });
	}

	// ---- hidden places ----
	auto AddCart = [this](const FVector2D& At, const FRotator& Rotation, bool bChest)
	{
		FCaveCart Cart;
		Cart.At = FVector(At, FloorZ(At) + (bChest ? -3.f : 10.f));
		Cart.Rotation = Rotation;
		Cart.bChest = bChest;
		Carts.Add(Cart);
	};
	for (int32 i = 0; i < Places.Num(); ++i)
	{
		if (Places[i].Corridor != INDEX_NONE)
		{
			const FCaveCorridor& C = Corridors[Places[i].Corridor];
			const float Length = LengthOf(C.Points);
			if (Order.bOldRails)
			{
				// Abandoned: pieces are missing or torn
				for (float Along = 90.f; Along < Length - 60.f; Along += RailLength)
				{
					const float Luck = Rand.FRand();
					FVector Way;
					const FVector P = WalkAlong(C.Points, Along, &Way);
					if (Luck < 0.14f)
					{
						continue;
					}
					FRotator Rot = AlongYaw(Way);
					Rot.Yaw += Rand.FRandRange(-3.f, 3.f);
					AddProp(Luck < 0.32f ? ECaveProp::BrokenRail : ECaveProp::Rail, FTransform(Rot, FVector(FVector2D(P), FloorZ(FVector2D(P)) - 2.f)));
				}
				FVector Way;
				const FVector P = WalkAlong(C.Points, Length * Rand.FRandRange(0.35f, 0.65f), &Way);
				FRotator Rot = AlongYaw(Way);
				if (Rand.FRand() < 0.4f)
				{
					// Derailed and tipped
					Rot.Yaw += 24.f;
					Rot.Roll = 14.f;
				}
				AddCart(FVector2D(P), Rot, false);
			}
			// Old timber
			for (float Along = 170.f; Along < Length - 100.f; Along += Rand.FRandRange(300.f, 400.f))
			{
				FVector Way;
				const FVector P = WalkAlong(C.Points, Along, &Way);
				const FVector Across = FVector(-Way.Y, Way.X, 0.0).GetSafeNormal();
				const FRotator Rot = AlongYaw(FVector(Way.X, Way.Y, 0.0).GetSafeNormal());
				const float Out = C.HalfWidth - 6.f;
				const float PostHeight = C.Height - 40.f;
				for (const float Side : { -1.f, 1.f })
				{
					AddProp(ECaveProp::Post, FTransform(Rot + FRotator(0.f, 0.f, Side * Rand.FRandRange(0.f, 4.f)), P + Across * Side * Out + FVector(0.0, 0.0, PostHeight * 0.5 - 6.0), FVector(1.f, 1.f, PostHeight / 208.f)));
				}
				// The beam runs along its own X
				AddProp(ECaveProp::Beam, FTransform(Rot + FRotator(Rand.FRandRange(-2.f, 2.f), 90.f, 0.f), P + FVector(0.0, 0.0, PostHeight - 4.0), FVector((Out + 22.f) / 102.f, 1.f, 1.f)));
			}
			// Somebody forgot a lantern at one end
			FVector Way;
			const FVector P = WalkAlong(C.Points, 60.f, &Way);
			const FVector Post = P + FVector(-Way.Y, Way.X, 0.0).GetSafeNormal() * (C.HalfWidth - 45.f);
			const float Yaw = AlongYaw(Way).Yaw - 60.f;
			AddProp(ECaveProp::LanternPost, FTransform(FRotator(0.f, Yaw, 0.f), FVector(FVector2D(Post), FloorZ(FVector2D(Post)) - 3.f)));
			Lights.Add({ Post + FRotator(0.f, Yaw, 0.f).RotateVector(FVector(46.0, 0.0, 180.0)), ELight::Lantern, i });
			continue;
		}

		const FCaveRoom& Room = Rooms[Places[i].Room];
		const FVector2D Middle(Room.At);
		auto Out = [&](float Angle, float FromWall)
		{
			const FVector2D P = Middle + FVector2D(FRotator(0.f, Room.Yaw + Angle, 0.f).Vector()) * (Room.Radius - FromWall);
			return FVector(P, FloorZ(P) - 3.f);
		};
		if (IsGasRoom(Room.Kind))
		{
			const bool bQuick = Room.Kind == ECaveRoom::QuickGas;
			AddProp(bQuick ? ECaveProp::QuickVent : ECaveProp::HeavyVent, FTransform(FRotator(0.f, Room.Yaw, 0.f), Room.At - FVector(0.0, 0.0, 6.0)));
			Lights.Add({ Room.At + FVector(0.0, 0.0, 75.0), bQuick ? ELight::QuickVent : ELight::HeavyVent, i });
			AddProp(ECaveProp::Stalagmites, FTransform(FRotator(0.f, Room.Yaw * 2.f, 0.f), Out(120.f, 25.f), FVector(Rand.FRandRange(0.5f, 0.7f))));
			AddProp(ECaveProp::Stalagmites, FTransform(FRotator(0.f, Room.Yaw * 3.f, 0.f), Out(-60.f, 20.f), FVector(Rand.FRandRange(0.45f, 0.6f))));
			continue;
		}
		const FVector Post = Out(180.f, 42.f);
		const float Yaw = Room.Yaw; // its arm points into the room
		if (!RockNear(FVector2D(Post), 15.f))
		{
			AddProp(ECaveProp::LanternPost, FTransform(FRotator(0.f, Yaw, 0.f), Post));
		}
		Lights.Add({ Post + FRotator(0.f, Yaw, 0.f).RotateVector(FVector(46.0, 0.0, 180.0)), ELight::Lantern, i });
		if (Room.Kind == ECaveRoom::Old)
		{
			AddCart(FVector2D(Out(0.f, 62.f)), FRotator(0.f, Room.Yaw + 180.f, 0.f), true);
			AddCart(FVector2D(Out(95.f, 80.f)), FRotator(0.f, Room.Yaw + 20.f, 12.f), false);
			AddProp(ECaveProp::Sacks, FTransform(FRotator(0.f, Room.Yaw, 0.f), Out(-75.f, 48.f), FVector(0.85f)));
		}
	}
}
