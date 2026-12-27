#include "WorkStations/RockVein.h"
#include "Math/RandomStream.h"
#include "WorkStations/RockVein.inl"

namespace
{
	const FColor VeinEdge(12, 0, 0); // burnt: its dark rim is what makes the glow stand out on a pale stone
	const FColor VeinCore(255, 0, 0);
	const FColor CrackEdge(0, 235, 0);
	const FColor CrackCore(0, 0, 0);
	/** One step of a crack over the stone, and how high it lies on it (cm) */
	constexpr float CrackStep = 4.5f;
	constexpr float CrackLift = 0.7f;

	int32 ShapeDigit(ANSICHAR C)
	{
		return C <= '9' && C >= '0' ? C - '0' : (C >= 'A' && C <= 'Z' ? C - 'A' + 10 : (C >= 'a' && C <= 'z' ? C - 'a' + 36 : (C == '+' ? 62 : 63)));
	}

	/** 0..1, the same for the same four numbers wherever it is asked */
	float VeinChance(int32 Seed, int32 Rock, int32 Stage, int32 Slot)
	{
		uint32 H = static_cast<uint32>(Seed) * 2654435761u ^ static_cast<uint32>(Rock) * 40503u ^ static_cast<uint32>(Stage) * 69069u ^ static_cast<uint32>(Slot) * 7919u;
		H ^= H >> 16;
		H *= 0x85ebca6bu;
		H ^= H >> 13;
		H *= 0xc2b2ae35u;
		H ^= H >> 16;
		return static_cast<float>(H & 0xffffffu) / 16777216.f;
	}

	/** One crack: walks over the stone in short, crooked steps and leaves a ribbon there. To = where it wants to (null: on along Heading). Returns the places it has been at */
	TArray<FVector> LayCrack(const FRockShape& Shape, FRandomStream& Rand, const FVector& Start, FVector Heading, const FVector* To, float Length, float HalfFrom, float HalfTo, const FColor& Edge, const FColor& Core, FRockCracks& Out)
	{
		TArray<FVector> Path = { Shape.Surface(Shape.WayTo(Start)) };
		float Turn = Rand.FRand() < 0.5f ? -1.f : 1.f;
		for (float Left = Length; Left > 0.5f; Left -= CrackStep)
		{
			const FVector P = Path.Last();
			const FVector N = Shape.Normal(Shape.WayTo(P));
			if (To)
			{
				Heading = *To - P;
			}
			Heading = FVector::VectorPlaneProject(Heading, N).GetSafeNormal();
			if (Heading.IsNearlyZero())
			{
				break;
			}
			const FVector Way = Heading.RotateAngleAxis(Turn * Rand.FRandRange(14.f, 44.f), N);
			Turn = Rand.FRand() < 0.8f ? -Turn : Turn;
			const FVector Next = Shape.Surface(Shape.WayTo(P + Way * FMath::Min(Left, CrackStep)));
			if (FVector::DistSquared(P, Next) > FMath::Square(4.f * CrackStep))
			{
				break; // over an edge into a fold: a crack ends there
			}
			Path.Add(Next);
		}
		if (Path.Num() < 2)
		{
			return Path;
		}
		static constexpr float Across[4] = { -1.f, -0.45f, 0.45f, 1.f };
		const int32 First = Out.Vertices.Num();
		for (int32 i = 0; i < Path.Num(); ++i)
		{
			const float Part = static_cast<float>(i) / (Path.Num() - 1);
			const FVector N = Shape.Normal(Shape.WayTo(Path[i]));
			const FVector Along = (Path[FMath::Min(i + 1, Path.Num() - 1)] - Path[FMath::Max(i - 1, 0)]).GetSafeNormal();
			const FVector Side = FVector::CrossProduct(N, Along).GetSafeNormal();
			const float Half = FMath::Lerp(HalfFrom, HalfTo, Part) * Rand.FRandRange(0.75f, 1.2f);
			for (int32 k = 0; k < 4; ++k)
			{
				Out.Vertices.Add(Path[i] + N * CrackLift + Side * (Across[k] * Half));
				Out.Normals.Add(N);
				Out.UVs.Add(FVector2D(i * CrackStep / 20.f, 0.5f + 0.5f * Across[k]));
				Out.Colors.Add(k == 0 || k == 3 ? Edge : Core);
			}
		}
		for (int32 i = 0; i + 1 < Path.Num(); ++i)
		{
			for (int32 k = 0; k < 3; ++k)
			{
				const int32 A = First + 4 * i + k; // clockwise as seen from outside: the engine's front
				Out.Triangles.Append({ A, A + 1, A + 4, A + 1, A + 5, A + 4 });
			}
		}
		return Path;
	}

	/** A jagged star of cracks, about as big as the place that counts as the vein */
	void LayVein(const FRockShape& Shape, const FVector& Spot, int32 Seed, float Grown, bool bGlow, FRockCracks& Out)
	{
		static constexpr float Lengths[4] = { 24.f, 14.f, 21.f, 12.f };
		const FVector N = Shape.Normal(Shape.WayTo(Spot));
		const FVector Level = FVector::CrossProduct(FVector::UpVector, N).GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
		const FColor& Edge = bGlow ? VeinEdge : CrackEdge;
		const FColor& Core = bGlow ? VeinCore : CrackCore;
		const float Thick = bGlow ? 1.65f : 0.75f;
		for (int32 Arm = 0; Arm < 4; ++Arm)
		{
			FRandomStream Rand(Seed * 31 + Arm * 977 + 5); // of its own, so that it only gets longer while it grows
			const float Angle = 90.f * Arm + 37.f * (Seed & 7) + Rand.FRandRange(-24.f, 24.f);
			const FVector Heading = Level.RotateAngleAxis(Angle, N);
			const TArray<FVector> Path = LayCrack(Shape, Rand, Spot, Heading, nullptr, Lengths[Arm] * Grown, 2.2f * Thick, bGlow ? 1.f : 0.4f, Edge, Core, Out);
			if (Arm % 2 == 0 && Path.Num() > 3)
			{
				FRandomStream Twig(Seed * 53 + Arm);
				LayCrack(Shape, Twig, Path[Path.Num() / 2], Heading.RotateAngleAxis(Twig.FRand() < 0.5f ? -58.f : 58.f, N), nullptr, 10.f * Grown, 1.1f * Thick, bGlow ? 0.8f : 0.3f, Edge, Core, Out);
			}
		}
	}
}

FRockShape::FRockShape(int32 Index)
{
	Middle = FVector(0.0, 0.0, RockShapeMiddle[Index]);
	Far.Reserve(RockShapeRows * RockShapeCols);
	for (int32 Row = 0; Row < RockShapeRows; ++Row)
	{
		const ANSICHAR* Text = RockShapeRow[Index][Row];
		for (int32 Col = 0; Col < RockShapeCols; ++Col, Text += 2)
		{
			Far.Add((ShapeDigit(Text[0]) * 64 + ShapeDigit(Text[1])) * RockShapeMost / 4095.f);
		}
	}
	static constexpr float Ups[NumSlots / SlotTurns] = { -18.f, 0.f, 18.f, 36.f, 54.f };
	for (int32 Slot = 0; Slot < NumSlots; ++Slot)
	{
		const int32 Row = Slot / SlotTurns;
		const FVector Way = FRotator(Ups[Row], 360.f / SlotTurns * (Slot % SlotTurns + 0.5f * (Row % 2)), 0.f).Vector();
		FSlot& S = Slots.AddDefaulted_GetRef();
		S.Spot = Surface(Way);
		S.Normal = Normal(Way);
		S.bGood = FVector::DotProduct(S.Normal, Way) > 0.5 && S.Normal.Z > -0.4 && S.Normal.Z < 0.88;
		// The star of cracks has to lie on it, not hang over an edge
		const FVector Level = FVector::CrossProduct(FVector::UpVector, S.Normal).GetSafeNormal();
		double Fold = 0.0;
		for (int32 k = 0; k < 12; ++k)
		{
			const double Out = k < 6 ? 13.0 : 20.0;
			const FVector Off = Surface(WayTo(S.Spot + Level.RotateAngleAxis(60.f * k, S.Normal) * Out)) - S.Spot;
			Fold = FMath::Max3(Fold, FMath::Abs(FVector::DotProduct(Off, S.Normal)) * 13.0 / Out, Off.Size() > 1.6 * Out ? 100.0 : 0.0);
		}
		S.bGood = S.bGood && Fold < 8.0;
		S.bFlat = S.bGood && Fold < 5.5;
	}
}

const FRockShape* FRockShape::Of(int32 Size, int32 Variant)
{
	static const FRockShape Shapes[4] = { FRockShape(0), FRockShape(1), FRockShape(2), FRockShape(3) };
	return Size == 1 || Size == 2 ? &Shapes[(Size - 1) * 2 + FMath::Clamp(Variant, 0, 1)] : nullptr;
}

float FRockShape::Reach(const FVector& Way) const
{
	const float Turn = static_cast<float>(FMath::Atan2(Way.Y, Way.X)) / UE_TWO_PI;
	const float Up = FMath::RadiansToDegrees(static_cast<float>(FMath::Atan2(Way.Z, Way.Size2D())));
	const float Col = (Turn < 0.f ? Turn + 1.f : Turn) * RockShapeCols;
	const float Row = FMath::Clamp((Up - RockShapeLow) / (90.f - RockShapeLow), 0.f, 1.f) * (RockShapeRows - 1);
	const int32 C = FMath::FloorToInt(Col);
	const int32 R = FMath::Min(FMath::FloorToInt(Row), RockShapeRows - 2);
	auto At = [this](int32 InRow, int32 InCol) { return Far[InRow * RockShapeCols + InCol % RockShapeCols]; };
	return FMath::Lerp(FMath::Lerp(At(R, C), At(R, C + 1), Col - C), FMath::Lerp(At(R + 1, C), At(R + 1, C + 1), Col - C), Row - R);
}

FVector FRockShape::Surface(const FVector& Way) const
{
	const FVector To = Way.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	return Middle + To * Reach(To);
}

FVector FRockShape::Normal(const FVector& Way) const
{
	const FVector To = Way.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	const FVector Side = FVector::CrossProduct(FMath::Abs(To.Z) > 0.95 ? FVector::ForwardVector : FVector::UpVector, To).GetSafeNormal();
	const FVector Up = FVector::CrossProduct(To, Side);
	constexpr double Off = 0.055; // about one step of the table
	const FVector N = FVector::CrossProduct(Surface(To + Side * Off) - Surface(To - Side * Off), Surface(To + Up * Off) - Surface(To - Up * Off)).GetSafeNormal(UE_SMALL_NUMBER, To);
	return FVector::DotProduct(N, To) < 0.0 ? -N : N;
}

bool FRockShape::Holds(const FVector& P) const
{
	const FVector Off = P - Middle;
	return Off.SizeSquared() < 1.0 || Off.Size() <= Reach(Off);
}

FVector FRockShape::Meet(const FVector& From, const FVector& Way) const
{
	constexpr float Step = 2.f;
	const FVector Ahead = Way.GetSafeNormal();
	if (!Ahead.IsNearlyZero() && !Holds(From))
	{
		for (float Along = Step; Along <= 130.f; Along += Step)
		{
			if (Holds(From + Ahead * Along))
			{
				return Surface(WayTo(From + Ahead * (Along - 0.5f * Step)));
			}
		}
	}
	return Surface(WayTo(From)); // only the hull was grazed, or the place is inside: straight out from there
}

int32 FRockVein::Choose(const FRockShape& Shape, const FTransform& Stone, const FRockVeinAsk& Ask, TFunctionRef<bool(const FVector& Spot, const FVector& Out)> IsOpen)
{
	const bool bMoves = Shape.HasSlot(Ask.Last);
	const FVector Last = bMoves ? Stone.TransformPosition(Shape.GetSlot(Ask.Last).Spot) : FVector::ZeroVector;
	const FVector Middle = Stone.TransformPosition(Shape.Middle);
	// Mostly on the side of whoever has just struck; now and then one has to walk round
	const bool bHisSide = Ask.bEye && VeinChance(Ask.Seed, Ask.Rock, Ask.Stage, FRockShape::NumSlots) < 0.7f;
	int32 Best = INDEX_NONE;
	float BestScore = -1.f;
	for (int32 i = 0; i < FRockShape::NumSlots; ++i)
	{
		const FRockShape::FSlot& Slot = Shape.GetSlot(i);
		const FVector Spot = Stone.TransformPosition(Slot.Spot);
		const double Up = Spot.Z - Stone.GetLocation().Z;
		if (!Slot.bGood || Up < Lowest || Up > Highest)
		{
			continue;
		}
		const FVector N = Stone.TransformVectorNoScale(Slot.Normal);
		float Score = VeinChance(Ask.Seed, Ask.Rock, Ask.Stage, i) + (Slot.bFlat ? 0.5f : 0.f);
		if (bMoves)
		{
			const float Moved = static_cast<float>(FVector::Dist(Spot, Last)) / FMath::Max(1.f, Ask.Move);
			Score += Moved >= 1.f ? 2.f : Moved; // too near is better than nowhere
		}
		if (Ask.Nests.Num() > 0)
		{
			double Near = 1.0e6;
			for (const FVector& Nest : Ask.Nests)
			{
				Near = FMath::Min(Near, FVector::Dist(Slot.Spot, Nest) * Stone.GetScale3D().X);
			}
			if (Near < Ask.NestClear)
			{
				continue; // a blow there would meet the crystal too
			}
			Score += Near < 2.2 * Ask.NestClear ? 0.8f : 0.f;
		}
		if (bHisSide && FVector::DotProduct((Ask.Eye - Spot).GetSafeNormal(), N) > 0.3)
		{
			Score += 1.f;
		}
		if (Score <= BestScore)
		{
			continue;
		}
		const FVector Flat(N.X, N.Y, 0.0);
		if (IsOpen(Spot, (Flat.Size() > 0.35 ? Flat : FVector(Spot.X - Middle.X, Spot.Y - Middle.Y, 0.0)).GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector)))
		{
			Best = i;
			BestScore = Score;
		}
	}
	return Best;
}

TArray<int32> FRockVein::Nests(const FRockShape& Shape, const FTransform& Stone, int32 Size, int32 Seed, int32 Rock)
{
	const int32 Num = Size == 2 ? 4 : 3; // two bits of damage each: one byte per stone goes out
	const float First = 360.f * VeinChance(Seed, Rock, 700, 0);
	TArray<int32> Out;
	for (int32 k = 0; k < Num; ++k)
	{
		const FVector Way = FRotator(14.f + 26.f * VeinChance(Seed, Rock, 701, k), First + (k + 0.3f * (VeinChance(Seed, Rock, 702, k) - 0.5f)) * 360.f / Num, 0.f).Vector();
		int32 Best = INDEX_NONE;
		double BestScore = -10.0;
		for (int32 i = 0; i < FRockShape::NumSlots; ++i)
		{
			const FRockShape::FSlot& Slot = Shape.GetSlot(i);
			const double Up = Slot.Spot.Z * Stone.GetScale3D().Z;
			if (!Slot.bGood || Up < Lowest + 12.0 || Up > Highest - 10.0)
			{
				continue;
			}
			double Near = 1.0e6;
			for (const int32 Other : Out)
			{
				Near = FMath::Min(Near, FVector::Dist(Slot.Spot, Shape.GetSlot(Other).Spot));
			}
			const double Score = FVector::DotProduct(Shape.WayTo(Slot.Spot), Way) + (Slot.bFlat ? 0.12 : 0.0) - (Near < 60.0 ? 1.0 : 0.0);
			if (Score > BestScore)
			{
				Best = i;
				BestScore = Score;
			}
		}
		if (Best != INDEX_NONE)
		{
			Out.Add(Best);
		}
	}
	return Out;
}

FRockVein::EPeel FRockVein::Peel(const FVector& Met, const FVector& Along, const FVector* Vein, float VeinReach, TConstArrayView<FVector> Nests, float NestReach, int32& OutNest)
{
	OutNest = INDEX_NONE;
	if (Vein && FVector::Dist(Met, *Vein) <= VeinReach)
	{
		return EPeel::Crack;
	}
	// The points stand out of the stone: the pick meets them on its way in
	const FVector Before = Met - Along.GetSafeNormal() * 40.0;
	double Nearest = NestReach;
	for (int32 i = 0; i < Nests.Num(); ++i)
	{
		const double Far = FMath::PointDistToSegment(Nests[i], Before, Met);
		if (Far <= Nearest)
		{
			Nearest = Far;
			OutNest = i;
		}
	}
	return OutNest != INDEX_NONE ? EPeel::Crystal : EPeel::Rough;
}

int32 FRockVein::PeelWear(int32 OnCrystal, int32 FromVein, int32 All, float CleanShare, int32 Most)
{
	return FMath::Clamp(OnCrystal + (IsClean(FromVein, All, CleanShare) ? 0 : 1), 0, Most);
}

void FRockVein::Draw(const FRockShape& Shape, int32 Slot, int32 Seed, float VeinGrown, TConstArrayView<FRockMark> Marks, float MarkGrown, FRockCracks& Out)
{
	for (int32 i = 0; i < Marks.Num(); ++i)
	{
		const FRockMark& M = Marks[i];
		const float Grown = i + 1 == Marks.Num() ? MarkGrown : 1.f;
		const FVector From = Shape.Surface(M.From);
		if (M.bSpent)
		{
			LayVein(Shape, From, M.Seed, 1.f, false, Out);
			continue;
		}
		// Where the pick bit, a few short cracks; the long one stops well before the vein
		FRandomStream Rand(M.Seed * 17 + 3);
		const FVector To = Shape.Surface(M.To);
		const FVector N = Shape.Normal(M.From);
		const FVector Ahead = FVector::VectorPlaneProject(To - From, N).GetSafeNormal(UE_SMALL_NUMBER, FVector::CrossProduct(N, FVector::ForwardVector));
		for (int32 k = 0; k < 3; ++k)
		{
			FRandomStream Spur(M.Seed * 29 + k);
			LayCrack(Shape, Spur, From, Ahead.RotateAngleAxis(90.f + 90.f * k + Spur.FRandRange(-25.f, 25.f), N), nullptr, Spur.FRandRange(6.f, 11.f), 1.7f, 0.4f, CrackEdge, CrackCore, Out);
		}
		const float Far = static_cast<float>(FMath::Acos(FMath::Clamp(FVector::DotProduct(M.From.GetSafeNormal(), M.To.GetSafeNormal()), -1.0, 1.0)) * 0.5 * (FVector::Dist(From, Shape.Middle) + FVector::Dist(To, Shape.Middle)));
		const float Length = FMath::Min(FMath::Max(Far * Rand.FRandRange(0.45f, 0.65f), 14.f), Far - 12.f);
		LayCrack(Shape, Rand, From, Ahead, &To, Length * Grown, 2.3f, 0.6f, CrackEdge, CrackCore, Out);
	}
	if (Shape.HasSlot(Slot))
	{
		LayVein(Shape, Shape.GetSlot(Slot).Spot, Seed, VeinGrown, true, Out);
	}
}
