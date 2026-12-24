#include "WorkStations/TuktukStow.h"

#include "WorkStations/CaveOddity.h"
#include "WorkStations/CornBasketCobs.h"
#include "WorkStations/GoodsShapes.h"

#include <algorithm>

namespace TuktukStow
{
	namespace
	{
		constexpr float NoModel = 1.e6f;
		/** Of the footprint, and how deep (cm) */
		constexpr float TipShare = 0.03f, StoneShare = 0.07f, TipsDeep = 3.5f;
		/** Straw and corn give way: what lies on a basket stands this far above its middle */
		constexpr float RimHigh = 38.5f, CollarHigh = 5.f;

		struct FBoth
		{
			FShape Way[2];
		};

		/** How far what it touches reaches from its middle: along, across and between (half cells). Its middle is held when nothing of this is negative */
		struct FReach
		{
			int32 To[8] = { -10000, -10000, -10000, -10000, -10000, -10000, -10000, -10000 };

			void Touch(const FShape& S, int32 X, int32 Y)
			{
				const int32 U = 2 * X - S.X + 1, V = 2 * Y - S.Y + 1;
				const int32 At[8] = { U, -U, V, -V, U + V, -U - V, U - V, V - U };
				for (int32 i = 0; i < 8; ++i)
				{
					To[i] = FMath::Max(To[i], At[i]);
				}
			}
		};

		void Finish(FShape& S)
		{
			TArray<float> Sorted;
			S.Tall = 0.f;
			for (int32 i = 0; i < S.Low.Num(); ++i)
			{
				if (S.Low[i] < NoModel)
				{
					Sorted.Add(S.Low[i]);
					S.Tall = FMath::Max(S.Tall, S.High[i]);
				}
			}
			Sorted.Sort();
			S.Tips = FMath::Max(1, FMath::FloorToInt(TipShare * S.Low.Num()));
			S.Settle = S.Tips;
			S.Lowest = Sorted.Num() > 0 ? Sorted[0] : 0.f;
			S.SoleLow = Sorted.Num() > 0 ? Sorted[FMath::Min(S.Tips, Sorted.Num() - 1)] : 0.f;
			FReach Reach;
			for (int32 i = 0; i < S.Low.Num(); ++i)
			{
				if (S.Low[i] <= S.SoleLow + 1.5f)
				{
					S.Sole.Add(static_cast<uint16>(i));
					Reach.Touch(S, i / S.Y, i % S.Y);
				}
			}
			S.SoleX = (Reach.To[0] + Reach.To[1]) / 2;
			S.SoleY = (Reach.To[2] + Reach.To[3]) / 2;
			for (int32 i = 0; i < 8; ++i)
			{
				S.Lean[i] = FMath::Max(0, -Reach.To[i]) + (i < 4 ? 2 : 3);
			}
			S.PerLayer = (Rows / S.X) * (Files / S.Y);
		}

		void Turn(const FShape& From, FShape& To)
		{
			To.X = From.Y;
			To.Y = From.X;
			To.Low.SetNumUninitialized(From.Low.Num());
			To.High.SetNumUninitialized(From.Low.Num());
			for (int32 i = 0; i < To.X; ++i)
			{
				for (int32 j = 0; j < To.Y; ++j)
				{
					const int32 K = j * From.Y + From.Y - 1 - i;
					To.Low[i * To.Y + j] = From.Low[K];
					To.High[i * To.Y + j] = From.High[K];
				}
			}
		}

		/** The corn in a basket, as far as something that lies on it does not press it down */
		void Heap(FShape& S, int32 Cobs, float Lift)
		{
			for (int32 c = 0; c < FMath::Min<int32>(Cobs, UE_ARRAY_COUNT(CornBasket::Cobs)); ++c)
			{
				const FVector3f Along = FQuat4f(CornBasket::Cobs[c].Rot).GetNormalized().RotateVector(FVector3f::ForwardVector);
				for (float t = -15.f; t <= 12.f; t += 1.5f)
				{
					const FVector3f At = CornBasket::Cobs[c].At + Along * t;
					const float R = t > 6.f ? 3.f : 4.6f;
					for (int32 i = 0; i < S.X * S.Y; ++i)
					{
						const float DX = static_cast<float>((i / S.Y + 0.5 - S.X * 0.5) * Cell) - At.X, DY = static_cast<float>((i % S.Y + 0.5 - S.Y * 0.5) * Cell) - At.Y;
						const float Left = R * R - DX * DX - DY * DY;
						if (Left > 0.f && S.Low[i] < NoModel)
						{
							S.High[i] = FMath::Max(S.High[i], FMath::Min(At.Z + Lift + FMath::Sqrt(Left), RimHigh + Lift));
						}
					}
				}
			}
		}

		void Make(const ACaveOddity* Piece, float Size, int32 Cobs, bool bCollar, FBoth& Out)
		{
			FShape& S = Out.Way[0];
			const FString Row = Piece->GetRow().ToString();
			const GoodsShapes::FBaked* Baked = nullptr;
			for (const GoodsShapes::FBaked& One : GoodsShapes::All)
			{
				Baked = Row.Equals(One.Row, ESearchCase::IgnoreCase) ? &One : Baked;
			}
			if (Baked)
			{
				S.X = FMath::Max(1, FMath::CeilToInt(Baked->X * Size - 0.3f));
				S.Y = FMath::Max(1, FMath::CeilToInt(Baked->Y * Size - 0.3f));
				S.Low.SetNumUninitialized(S.X * S.Y);
				S.High.SetNumUninitialized(S.X * S.Y);
				for (int32 i = 0; i < S.X * S.Y; ++i)
				{
					const int32 X = FMath::FloorToInt((i / S.Y + 0.5f - S.X * 0.5f) / Size + Baked->X * 0.5f), Y = FMath::FloorToInt((i % S.Y + 0.5f - S.Y * 0.5f) / Size + Baked->Y * 0.5f);
					const int32 K = FMath::Clamp(X, 0, Baked->X - 1) * Baked->Y + FMath::Clamp(Y, 0, Baked->Y - 1);
					S.Low[i] = Baked->Low[K] == 255 ? NoModel : Baked->Low[K] * 0.25f * Size;
					S.High[i] = Baked->High[K] == 255 ? -NoModel : Baked->High[K] * 0.25f * Size;
				}
				if (Piece->IsBasket())
				{
					for (float& High : S.High)
					{
						High += bCollar && High > 25.f ? CollarHigh : 0.f;
					}
					Heap(S, Cobs, bCollar ? CollarHigh : 0.f);
				}
			}
			else // a find of the mine: its body
			{
				const FVector Half = Piece->GetHalfSize();
				S.X = FMath::Max(1, FMath::CeilToInt((2.0 * Half.X - 0.6) / Cell));
				S.Y = FMath::Max(1, FMath::CeilToInt((2.0 * Half.Y - 0.6) / Cell));
				S.Low.Init(0.f, S.X * S.Y);
				S.High.Init(static_cast<float>(2.0 * Half.Z), S.X * S.Y);
				if (Piece->IsA<ACaveOddityBall>())
				{
					for (int32 i = 0; i < S.X * S.Y; ++i)
					{
						const double Left = Half.Z * Half.Z - FMath::Square((i / S.Y + 0.5 - S.X * 0.5) * Cell) - FMath::Square((i % S.Y + 0.5 - S.Y * 0.5) * Cell);
						S.Low[i] = Left > 0.0 ? static_cast<float>(Half.Z - FMath::Sqrt(Left)) : NoModel;
						S.High[i] = Left > 0.0 ? static_cast<float>(Half.Z + FMath::Sqrt(Left)) : -NoModel;
					}
				}
			}
			Turn(S, Out.Way[1]);
			Finish(Out.Way[0]);
			Finish(Out.Way[1]);
			if (Baked && Baked->Low == GoodsShapes::StoneLow)
			{
				Out.Way[0].Settle = Out.Way[1].Settle = FMath::Max(1, FMath::FloorToInt(StoneShare * S.Low.Num()));
			}
		}

		/** The highest cell under a footprint of X x Y cells whose lower corner lies here */
		void HighestUnder(const TArray<float>& Top, int32 X, int32 Y, TArray<float>& Out)
		{
			// Twice as wide with every step, then two of them side by side
			auto Merge = [](float* Into, const float* With, int32 Num) // With lies behind Into: going up, nothing is read after it was changed
			{
				int32 i = 0;
				for (; i + 4 <= Num; i += 4)
				{
					VectorStore(VectorMax(VectorLoad(Into + i), VectorLoad(With + i)), Into + i);
				}
				for (; i < Num; ++i)
				{
					Into[i] = FMath::Max(Into[i], With[i]);
				}
			};
			Out = Top;
			for (int32 Have = 1; Have < Y;)
			{
				const int32 Step = FMath::Min(Have, Y - Have);
				for (int32 l = 0; l < Rows; ++l)
				{
					float* P = Out.GetData() + l * Files;
					Merge(P, P + Step, Files - Step);
				}
				Have += Step;
			}
			for (int32 Have = 1; Have < X;)
			{
				const int32 Step = FMath::Min(Have, X - Have);
				Merge(Out.GetData(), Out.GetData() + Step * Files, (Rows - Step) * Files);
				Have += Step;
			}
		}
	}

	FThing ThingOf(const ACaveOddity* Piece)
	{
		// Made once for every kind, size and filling
		static TMap<TTuple<FName, int32, int32>, TUniquePtr<FBoth>> Known;
		const bool bCollar = Piece->IsBasket() && Piece->GetCobsLift() > 0.f;
		const int32 Cobs = Piece->IsBasket() ? Piece->GetCobsShown() : 0;
		const FVector Half = Piece->GetHalfSize();
		const float Size = Piece->GetLootStone() > 0 ? ACaveOddity::SizeOfStone(Piece->GetLootStone()) : 1.f;
		TUniquePtr<FBoth>& Both = Known.FindOrAdd(MakeTuple(Piece->GetRow(), FMath::RoundToInt(Half.GetMax() * 10.0), Cobs + (bCollar ? 100 : 0)));
		if (!Both)
		{
			Both = MakeUnique<FBoth>();
			Make(Piece, Size, Cobs, bCollar, *Both);
		}
		FThing Thing;
		Thing.Kind = Piece->GetRow();
		Thing.Way[0] = &Both->Way[0];
		Thing.Way[1] = &Both->Way[1];
		Thing.HalfHeight = Half.Z;
		Thing.bNests = Piece->IsBasket();
		return Thing;
	}

	FTransform ToBed(const FThing& Thing, const FPut& Put)
	{
		const FShape& S = *Thing.Way[Put.bTurned];
		return FTransform(FRotator(0.f, Put.bTurned ? 90.f : 0.f, 0.f), FVector(TuktukShape::BedBack + (Put.X + S.X * 0.5) * Cell, (Put.Y + S.Y * 0.5) * Cell - TuktukShape::BedSide,
			TuktukShape::BedFloor + Put.Z + Thing.HalfHeight));
	}

	bool FromBed(const FThing& Thing, const FTransform& OnBed, FPut& Out)
	{
		const FVector Ahead = OnBed.GetUnitAxis(EAxis::X);
		if (OnBed.GetUnitAxis(EAxis::Z).Z < 0.999)
		{
			return false;
		}
		Out.bTurned = FMath::Abs(Ahead.Y) > FMath::Abs(Ahead.X);
		const FShape& S = *Thing.Way[Out.bTurned];
		const FVector At = OnBed.GetLocation();
		const double X = (At.X - TuktukShape::BedBack) / Cell - S.X * 0.5, Y = (At.Y + TuktukShape::BedSide) / Cell - S.Y * 0.5;
		Out.X = FMath::RoundToInt32(X);
		Out.Y = FMath::RoundToInt32(Y);
		Out.Z = static_cast<float>(At.Z - TuktukShape::BedFloor - Thing.HalfHeight);
		return FMath::Abs(X - Out.X) < 0.1 && FMath::Abs(Y - Out.Y) < 0.1 && Out.X >= 0 && Out.Y >= 0 && Out.X + S.X <= Rows && Out.Y + S.Y <= Files
			&& FMath::Max(FMath::Abs(Ahead.X), FMath::Abs(Ahead.Y)) > 0.999;
	}

	FLoad::FLoad()
	{
		Top.Init(0.f, Rows * Files);
	}

	void FLoad::Add(const FThing& Thing, const FPut& Put)
	{
		const FShape& S = *Thing.Way[Put.bTurned];
		for (int32 i = 0; i < S.X; ++i)
		{
			float* RESTRICT Line = &Top[(Put.X + i) * Files + Put.Y];
			const float* RESTRICT High = &S.High[i * S.Y];
			for (int32 j = 0; j < S.Y; ++j)
			{
				Line[j] = FMath::Max(Line[j], Put.Z + High[j]);
			}
		}
		Lying.Add({ Put.X, Put.X + S.X, Put.Y, Put.Y + S.Y, Put.Z, Put.Z + S.Tall, Thing.Kind, Put.bTurned });
	}

	float FLoad::FirstTouch(const FThing& Thing, const FPut& Put) const
	{
		const FShape& S = *Thing.Way[Put.bTurned];
		float First = -NoModel;
		VectorRegister4Float Four = VectorSetFloat1(First);
		for (int32 i = 0; i < S.X; ++i)
		{
			const float* RESTRICT Line = &Top[(Put.X + i) * Files + Put.Y];
			const float* RESTRICT Low = &S.Low[i * S.Y];
			int32 j = 0;
			for (; j + 4 <= S.Y; j += 4)
			{
				Four = VectorMax(Four, VectorSubtract(VectorLoad(Line + j), VectorLoad(Low + j)));
			}
			for (; j < S.Y; ++j)
			{
				First = FMath::Max(First, Line[j] - Low[j]);
			}
		}
		float Out[4];
		VectorStore(Four, Out);
		return FMath::Max(First, FMath::Max(FMath::Max(Out[0], Out[1]), FMath::Max(Out[2], Out[3])));
	}

	EHold FLoad::Land(const FThing& Thing, FPut& Put, float First, float* OutHeld) const
	{
		// It comes down until it touches; a few cells of knots and tips go into what is below
		const FShape& S = *Thing.Way[Put.bTurned];
		constexpr int32 Steps = static_cast<int32>(TipsDeep * 4.f);
		int32 Count[Steps] = {};
		// Most cells are far from touching: four at a time are passed over, the rest is looked at exactly
		auto NoneAbove = [](const float* Line, const float* Low, const VectorRegister4Float& Limit)
		{
			return !VectorAnyGreaterThan(VectorSubtract(VectorLoad(Line), VectorLoad(Low)), Limit);
		};
		const VectorRegister4Float TipLimit = VectorSetFloat1(First - TipsDeep - 0.01f);
		for (int32 i = 0; i < S.X; ++i)
		{
			const float* RESTRICT Line = &Top[(Put.X + i) * Files + Put.Y];
			const float* RESTRICT Low = &S.Low[i * S.Y];
			for (int32 j = 0; j < S.Y; ++j)
			{
				if (j + 4 <= S.Y && NoneAbove(Line + j, Low + j, TipLimit))
				{
					j += 3;
					continue;
				}
				if (const float Under = First - Line[j] + Low[j]; Under < TipsDeep)
				{
					++Count[FMath::Min(Steps - 1, static_cast<int32>(Under * 4.f))];
				}
			}
		}
		int32 Deep = 0;
		const int32 May = First > 0.1f - S.Lowest ? S.Settle : S.Tips; // into the boards of the floor goes a tip at most
		for (int32 In = Count[0]; In <= May && Deep < Steps; In += Deep < Steps ? Count[Deep] : 0)
		{
			++Deep;
		}
		Put.Z = First - Deep * 0.25f;

		// Its middle lies within what it touches
		FReach Reach;
		const VectorRegister4Float TouchLimit = VectorSetFloat1(Put.Z - 1.51f);
		for (int32 i = 0; i < S.X; ++i)
		{
			const float* RESTRICT Line = &Top[(Put.X + i) * Files + Put.Y];
			const float* RESTRICT Low = &S.Low[i * S.Y];
			int32 From = -1, To = -1;
			for (int32 j = 0; j < S.Y; ++j)
			{
				if (j + 4 <= S.Y && NoneAbove(Line + j, Low + j, TouchLimit))
				{
					j += 3;
					continue;
				}
				if (Put.Z + Low[j] - Line[j] <= 1.5f)
				{
					From = From < 0 ? j : From;
					To = j;
				}
			}
			if (From >= 0)
			{
				Reach.Touch(S, i, From);
				Reach.Touch(S, i, To);
			}
		}
		for (int32 i = 0; i < 8; ++i)
		{
			if (Reach.To[i] < -S.Lean[i])
			{
				return EHold::None;
			}
		}

		int32 Held[3] = {};
		for (const uint16 K : S.Sole)
		{
			const float Gap = Put.Z + S.Low[K] - Top[(Put.X + K / S.Y) * Files + Put.Y + K % S.Y];
			Held[0] += Gap <= 2.5f;
			Held[1] += Gap <= 5.f;
			Held[2] += Gap <= 8.f;
		}
		const float All = static_cast<float>(FMath::Max(1, S.Sole.Num()));
		if (OutHeld)
		{
			*OutHeld = Held[0] / All;
		}
		// A heap or a single back under the middle of it is not enough: around it one sees through
		const bool bWide = Reach.To[0] + Reach.To[1] >= S.SoleX && Reach.To[2] + Reach.To[3] >= S.SoleY;
		return Held[0] >= 0.7f * All ? EHold::Firm : Held[1] >= 0.65f * All ? EHold::Good : !bWide ? EHold::None : Held[2] >= 0.5f * All ? EHold::Fair : EHold::Balanced;
	}

	bool FLoad::Fits(const FThing& Thing, const FPut& Put, bool bAimed, float& OutCost) const
	{
		const FShape& S = *Thing.Way[Put.bTurned];
		const int32 X0 = Put.X, X1 = Put.X + S.X, Y0 = Put.Y, Y1 = Put.Y + S.Y;
		const float Z1 = Put.Z + S.Tall;
		// Leans on the front wall or a neighbour, on a side board or a neighbour; or lies exactly on one of its kind
		bool bEndOpen = X1 != Rows, bSideOpen = Y0 != 0 && Y1 != Files, bAlone = true, bCross = false;
		for (const FLies& L : Lying)
		{
			const int32 OX = FMath::Min(L.X1, X1) - FMath::Max(L.X0, X0), OY = FMath::Min(L.Y1, Y1) - FMath::Max(L.Y0, Y0);
			if (OX < 0 || OY < 0)
			{
				continue;
			}
			const float OZ = FMath::Min(L.Z1, Z1) - FMath::Max(L.Z0, Put.Z);
			const bool bKin = L.Kind == Thing.Kind, bOver = OX > 0 && OY > 0, bSame = bKin && L.bTurned == Put.bTurned && L.X0 == X0 && L.Y0 == Y0;
			if (bOver && OZ > (S.Settle > S.Tips ? 8.f : 6.f) && !(bSame && Thing.bNests))
			{
				return false;
			}
			bEndOpen &= !(OX == 0 && OY > 0 && OZ > 2.f);
			bSideOpen &= !(OY == 0 && OX > 0 && OZ > 2.f);
			if (bSame)
			{
				bEndOpen = bSideOpen = bAlone = false;
			}
			bCross |= bKin && L.bTurned != Put.bTurned;
		}
		OutCost = (bEndOpen ? (bAimed ? 15.f : 5.f) : 0.f) + (bSideOpen ? (bAimed ? 15.f : 5.f) : 0.f) + (bAlone ? 2.f : 0.f) + (bCross ? (bAimed ? 10.f : 6.f) : 0.f)
			+ (S.PerLayer < Thing.Way[!Put.bTurned]->PerLayer ? 8.f : 0.f);
		return true;
	}

	bool FLoad::FindPlace(const FThing& Thing, const FVector2D* Aim, FPut& Out) const
	{
		// Every corner the walls and the pieces make, first judged by the highest thing below, the likeliest ones then let down for real
		constexpr int32 Looked = 320, LetDown = 110, Others = 160;
		constexpr float CostOf[] = { 0.f, 14.f, 40.f, 70.f, 0.f };
		auto Base = [&](const FShape& S, const FPut& P)
		{
			return Aim ? 0.35f * P.Z + static_cast<float>(FVector2D::Distance(*Aim, FVector2D(TuktukShape::BedBack + (P.X + S.X * 0.5) * Cell, (P.Y + S.Y * 0.5) * Cell - TuktukShape::BedSide)))
				: P.Z + 0.06f * (Rows - P.X - S.X) + 0.01f * P.Y;
		};
		TArray<FTry> Tries;
		Tries.Reserve(4096);
		TArray<float> Highest;
		for (const bool bTurned : { false, true })
		{
			const FShape& S = *Thing.Way[bTurned];
			if (S.X > Rows || S.Y > Files)
			{
				continue;
			}
			bool bX[Rows + 1] = {}, bY[Files + 1] = {};
			auto Mark = [](bool* Line, int32 Last, int32 At)
			{
				if (At >= 0 && At <= Last)
				{
					Line[At] = true;
				}
			};
			Mark(bX, Rows - S.X, 0);
			Mark(bX, Rows - S.X, Rows - S.X);
			Mark(bY, Files - S.Y, 0);
			Mark(bY, Files - S.Y, Files - S.Y);
			for (const FLies& L : Lying)
			{
				for (const int32 At : { L.X0 - S.X, L.X1, L.X0, L.X1 - S.X })
				{
					Mark(bX, Rows - S.X, At);
				}
				for (const int32 At : { L.Y0 - S.Y, L.Y1, L.Y0, L.Y1 - S.Y })
				{
					Mark(bY, Files - S.Y, At);
				}
			}
			HighestUnder(Top, S.X, S.Y, Highest);
			for (int32 X = 0; X <= Rows - S.X; ++X)
			{
				for (int32 Y = 0; bX[X] && Y <= Files - S.Y; ++Y)
				{
					FPut Put{ X, Y, bTurned, Highest[X * Files + Y] - S.SoleLow };
					if (bY[Y] && Put.Z + S.Tall - 12.f <= Most)
					{
						Tries.Add({ Put, Base(S, Put) });
					}
				}
			}
		}
		auto Better = [](const FTry& A, const FTry& B) { return A.Score < B.Score; };
		float Best = MAX_flt;
		auto Look = [&](TArrayView<FTry> Some)
		{
			for (FTry& Try : Some)
			{
				float Cost = 0.f;
				Try.Score += Fits(Thing, Try.Put, Aim != nullptr, Cost) ? Cost : 100.f; // it may still come down further than it looks
			}
			std::sort(Some.GetData(), Some.GetData() + Some.Num(), Better);
			int32 Done = 0;
			for (const FTry& Try : Some)
			{
				if (Best < MAX_flt && (Try.Score > Best + 6.f || Done >= LetDown))
				{
					break;
				}
				FPut Put = Try.Put;
				const FShape& S = *Thing.Way[Put.bTurned];
				const float First = FirstTouch(Thing, Put);
				Put.Z = First - TipsDeep;
				if (Put.Z + S.Tall > Most || Base(S, Put) >= Best)
				{
					continue; // too high, or worse whatever else it has
				}
				++Done;
				float Held = 0.f, Cost = 0.f;
				Put.Z = First;
				if (!Fits(Thing, Put, Aim != nullptr, Cost))
				{
					continue; // it already stands in another one, and it only comes down further
				}
				const EHold Hold = Land(Thing, Put, First, &Held);
				if (Hold == EHold::None || Put.Z + S.Tall > Most || !Fits(Thing, Put, Aim != nullptr, Cost))
				{
					continue;
				}
				const float Score = Base(S, Put) + Cost + 6.f * (1.f - Held) + CostOf[static_cast<int32>(Hold)];
				if (Score < Best)
				{
					Best = Score;
					Out = Put;
				}
			}
		};
		const int32 First = FMath::Min(Looked, Tries.Num());
		if (Tries.Num() > Looked)
		{
			std::nth_element(Tries.GetData(), Tries.GetData() + Looked, Tries.GetData() + Tries.Num(), Better);
		}
		Look(TArrayView<FTry>(Tries.GetData(), First));
		if (const int32 Left = Tries.Num() - First; Best == MAX_flt && Left > 0)
		{
			// Nothing among the likeliest ones, or nothing near where he aims: the lowest of all the others
			FTry* From = Tries.GetData() + First;
			const int32 More = FMath::Min(Others, Left);
			if (Left > More)
			{
				std::nth_element(From, From + More, From + Left, [](const FTry& A, const FTry& B) { return A.Put.Z < B.Put.Z; });
			}
			Look(TArrayView<FTry>(From, More));
		}
		return Best < MAX_flt;
	}
}
