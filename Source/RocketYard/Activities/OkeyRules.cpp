#include "Activities/OkeyRules.h"
#include "Algo/Reverse.h"

namespace RYOkeyLocal
{
	/** 0..Count-1, all equally likely: the few numbers above the last full multiple of Count would favour the low ones, they are drawn again.
	 *  Not for ever, in case somebody's Random always returns the same. */
	int32 Below(uint32 Count, TFunctionRef<uint32()> Random)
	{
		const uint32 Over = (0u - Count) % Count; // 2^32 % Count
		uint32 Bits = Random();
		for (int32 Tries = 0; Bits > MAX_uint32 - Over && Tries < 32; ++Tries)
		{
			Bits = Random();
		}
		return static_cast<int32>(Bits % Count);
	}

	/** The face a tile counts as: the false joker is the okey's own number and colour */
	uint8 WorthFace(uint8 Tile, uint8 Indicator)
	{
		return RYOkey::IsFalseJoker(Tile) ? RYOkey::OkeyFace(Indicator) : RYOkey::FaceOf(Tile);
	}

	/** Okeys on one side, everything else on the other. False: something in there is no tile, or one is there twice. */
	bool Split(const TArray<uint8>& Tiles, uint8 Indicator, TArray<uint8>& OutReal, TArray<uint8>& OutOkeys)
	{
		for (int32 i = 0; i < Tiles.Num(); ++i)
		{
			if (WorthFace(Tiles[i], Indicator) >= RYOkey::FalseFace)
			{
				return false;
			}
			for (int32 k = 0; k < i; ++k)
			{
				if (Tiles[k] == Tiles[i])
				{
					return false;
				}
			}
			(RYOkey::IsOkey(Tiles[i], Indicator) ? OutOkeys : OutReal).Add(Tiles[i]);
		}
		return true;
	}

	/** What a group is: a run from Low up in one colour, or a set of Low */
	struct FReading
	{
		bool bRun = false;
		int32 Low = 0;
		int32 Colour = 0;
		int32 Sum = 0;
		/** in order */
		TArray<uint8> Tiles;
	};

	/** The run that begins with Low, if all the tiles have a place in it and the okeys fill the rest. 14 is the 1 after the 13. */
	bool ReadRun(const TArray<uint8>& Real, const TArray<uint8>& Okeys, uint8 Indicator, int32 Low, FReading& Out)
	{
		const int32 Num = Real.Num() + Okeys.Num();
		TArray<uint8> Left = Real;
		int32 NextOkey = 0;
		Out.Tiles.Reset();
		Out.Sum = 0;
		for (int32 i = 0; i < Num; ++i)
		{
			const int32 Number = (Low + i - 1) % 13 + 1;
			const int32 At = Left.IndexOfByPredicate([Indicator, Number](uint8 Tile) { return RYOkey::NumberOfFace(WorthFace(Tile, Indicator)) == Number; });
			if (At != INDEX_NONE)
			{
				Out.Tiles.Add(Left[At]);
				Left.RemoveAt(At);
			}
			else if (NextOkey < Okeys.Num())
			{
				Out.Tiles.Add(Okeys[NextOkey++]);
			}
			else
			{
				return false;
			}
			Out.Sum += Number;
		}
		Out.bRun = true;
		Out.Low = Low;
		return true;
	}

	/** One tile and two okeys may be a run or a set: what is worth more counts, the run if it is the same */
	bool Read(ERYOkeyMode Mode, const TArray<uint8>& Group, uint8 Indicator, FReading& Out)
	{
		const int32 Num = Group.Num();
		TArray<uint8> Real, Okeys;
		if (Num < 3 || Num > 14 || !Split(Group, Indicator, Real, Okeys) || Real.Num() == 0)
		{
			return false;
		}
		Okeys.Sort(); // the same tiles always give the same order
		Real.Sort([Indicator](uint8 A, uint8 B)
		{
			const uint8 FaceA = WorthFace(A, Indicator), FaceB = WorthFace(B, Indicator);
			return FaceA != FaceB ? FaceA < FaceB : A < B;
		});
		const uint8 Face = WorthFace(Real[0], Indicator);
		const int32 Colour = RYOkey::ColourOfFace(Face);
		const int32 Number = RYOkey::NumberOfFace(Face);
		bool bOneColour = true, bOneNumber = true, bNoColourTwice = true;
		uint32 Colours = 0;
		for (const uint8 Tile : Real)
		{
			const uint8 Other = WorthFace(Tile, Indicator);
			const uint32 Bit = 1u << RYOkey::ColourOfFace(Other);
			bOneColour &= RYOkey::ColourOfFace(Other) == Colour;
			bOneNumber &= RYOkey::NumberOfFace(Other) == Number;
			bNoColourTwice &= (Colours & Bit) == 0;
			Colours |= Bit;
		}
		bool bFound = false;
		Out = FReading();
		if (bOneColour)
		{
			// The highest place first: that puts an okey without a hole to fill at the high end, and at the low end when the 13 is reached.
			for (int32 Low = 14 - Num; Low >= 1 && !bFound; --Low)
			{
				bFound = ReadRun(Real, Okeys, Indicator, Low, Out);
			}
			if (!bFound && Mode == ERYOkeyMode::Plain)
			{
				bFound = ReadRun(Real, Okeys, Indicator, 15 - Num, Out); // ends with 12-13-1
			}
			Out.Colour = Colour;
		}
		if (bOneNumber && bNoColourTwice && Num <= 4 && (!bFound || Number * Num > Out.Sum))
		{
			bFound = true;
			Out.bRun = false;
			Out.Low = Number;
			Out.Sum = Number * Num;
			Out.Tiles = Real;
			Out.Tiles.Append(Okeys);
		}
		return bFound;
	}

	/** What lies on the table, from its order alone. A single tile with two okeys is a run wherever it can be one: Read puts the tile of such a set
	 *  first, and only does so with a 13. */
	bool ReadLaid(const TArray<uint8>& Tiles, uint8 Indicator, bool& bOutRun, int32& OutLow, uint32& OutColours)
	{
		int32 FirstAt = INDEX_NONE, FirstNumber = 0;
		bOutRun = true;
		OutColours = 0;
		for (int32 i = 0; i < Tiles.Num(); ++i)
		{
			const uint8 Face = WorthFace(Tiles[i], Indicator);
			if (Face >= RYOkey::FalseFace)
			{
				return false;
			}
			if (RYOkey::IsOkey(Tiles[i], Indicator))
			{
				continue;
			}
			const int32 Number = RYOkey::NumberOfFace(Face);
			OutColours |= 1u << RYOkey::ColourOfFace(Face);
			if (FirstAt == INDEX_NONE)
			{
				FirstAt = i;
				FirstNumber = Number;
			}
			else if (Number == FirstNumber)
			{
				bOutRun = false;
			}
		}
		if (FirstAt == INDEX_NONE || Tiles.Num() < 3)
		{
			return false;
		}
		OutLow = FirstNumber - FirstAt;
		if (OutLow < 1 || OutLow + Tiles.Num() - 1 > 13)
		{
			bOutRun = false;
		}
		if (!bOutRun)
		{
			OutLow = FirstNumber;
		}
		return true;
	}

	/** The best runs and sets in a hand. It goes through the numbers from 1 up; at each number first come the sets one can make there, then the
	 *  colours one by one: which runs go on, which begin. For all that follows it only matters how many runs of a colour are still too short
	 *  (one or two tiles: they have to go on), how many are long enough and could go on, and how many okeys are left. That makes few different
	 *  states, of each only the best way there is kept, and the result is still the true best one.
	 *  What it adds up is what a way gives away: the tiles that stay over. That never gets less on the way, so it first looks only at ways that give
	 *  away a little, and at more only when none of them comes to the end. A full hand has many ways, but one that wastes almost nothing. */
	class FSearch
	{
	public:
		/** bAllOut, 101: as many tiles as possible count, as in the plain game, not the highest sum */
		FSearch(ERYOkeyMode InMode, const TArray<uint8>& Hand, uint8 Indicator, bool bAllOut = false)
			: bByTiles(InMode == ERYOkeyMode::Plain || bAllOut)
			, Last(InMode == ERYOkeyMode::Plain ? 14 : 13)
		{
			for (const uint8 Tile : Hand)
			{
				const uint8 Face = WorthFace(Tile, Indicator);
				if (Face >= RYOkey::FalseFace)
				{
					continue; // no tile: stays in the rest
				}
				FPlace& Place = RYOkey::IsOkey(Tile, Indicator) ? Okeys : Places[RYOkey::ColourOfFace(Face)][RYOkey::NumberOfFace(Face)];
				if (Place.Num < 2 && (Place.Num == 0 || Place.Tiles[0] != Tile))
				{
					Place.Tiles[Place.Num++] = Tile;
				}
			}
			Run();
		}

		/** How many tiles are in groups (when it goes by tiles) */
		int32 GetCovered() const { return (GetScore() + RealScore - 1) / RealScore; }
		/** The higher the better: by the tiles or by the sum */
		int32 GetScore() const { return Total - Least; }

		void GetGroups(TArray<TArray<uint8>>& OutGroups) const
		{
			TArray<int32> Way;
			for (int32 i = Best; i != INDEX_NONE; i = States[i].From)
			{
				Way.Add(i);
			}
			Algo::Reverse(Way);

			struct FOpenRun
			{
				int32 Colour;
				int32 End;
				TArray<uint8> Tiles;
			};
			TArray<FOpenRun> Runs;
			int32 Used[4][15] = {};
			int32 UsedOkeys = 0;
			auto Take = [&](int32 Colour, int32 Number, int32 Free)
			{
				const int32 At = Number == 14 ? 1 : Number;
				return Free > 0 ? Places[Colour][At].Tiles[Used[Colour][At]++] : Okeys.Tiles[UsedOkeys++];
			};
			for (int32 Step = 1; Step < Way.Num(); ++Step)
			{
				const int32 Number = (Step - 1) / 5 + 1;
				const int32 Colour = (Step - 1) % 5 - 1;
				const uint64 Before = States[Way[Step - 1]].Key;
				const uint32 Choice = States[Way[Step]].Choice;
				if (Colour < 0)
				{
					// One after the other into the sets by turns: the two equal ones follow each other and so never meet
					TArray<uint8> Tiles;
					for (int32 c = 0; c < 4; ++c)
					{
						for (int32 i = Field(Choice, c * 2, 2); i > 0; --i)
						{
							Tiles.Add(Take(c, Number, 1));
						}
					}
					for (int32 i = Field(Choice, 8, 2); i > 0; --i)
					{
						Tiles.Add(Take(0, Number, 0));
					}
					const int32 Sets = (Tiles.Num() + 3) / 4;
					const int32 FirstSet = OutGroups.Num();
					OutGroups.AddDefaulted(Sets);
					for (int32 i = 0; i < Tiles.Num(); ++i)
					{
						OutGroups[FirstSet + i % Sets].Add(Tiles[i]);
					}
					continue;
				}
				int32 More = Field(Choice, 0, 4);
				int32 Free = FreeHere(Before, Colour, Number) - Field(Choice, 4, 2);
				int32 LongOnes = FMath::Min(More, Field(Before, RunBits(Colour, 3), 3));
				More -= LongOnes;
				for (FOpenRun& Open : Runs)
				{
					if (Open.Colour != Colour || Open.End != Number - 1 || (Open.Tiles.Num() >= 3 && LongOnes-- <= 0))
					{
						continue;
					}
					Open.Tiles.Add(Take(Colour, Number, Free--));
					Open.End = Number;
				}
				for (; More > 0; --More)
				{
					FOpenRun& New = Runs.AddDefaulted_GetRef();
					New.Colour = Colour;
					New.End = Number;
					New.Tiles.Add(Take(Colour, Number, Free--));
				}
			}
			for (FOpenRun& Done : Runs)
			{
				OutGroups.Add(MoveTemp(Done.Tiles));
			}
		}

	private:
		struct FPlace
		{
			int32 Num = 0;
			uint8 Tiles[2] = { 0, 0 };
		};
		struct FState
		{
			uint64 Key;
			/** What the tiles left over so far would have counted, and what the okeys could have counted more */
			int32 Waste;
			int32 From;
			uint32 Choice;
		};

		/** Plain: a tile counts this much, an okey one less, so that of two equally good ways the one that keeps an okey free wins.
		 *  101: a tile counts its number this many times and one more, so that of two equal sums the one with more tiles wins. */
		static constexpr int32 RealScore = 256;
		static constexpr int32 OkeyLess = 1;

		// The key: for each colour how many runs with 1, 2 and more tiles end at the last number (3 bits each); how many of its ones are kept for
		// 12-13-1 (2 bits); the okeys left (2 bits); how many tiles of the colours still to come the sets of this number take (2 bits each).
		static constexpr int32 KeptBits = 36;
		static constexpr int32 OkeyBits = 44;
		static constexpr int32 SetBits = 46;
		static constexpr int32 RunBits(int32 Colour, int32 Length) { return Colour * 9 + (Length - 1) * 3; }
		static int32 Field(uint64 Key, int32 Shift, int32 Bits) { return static_cast<int32>(Key >> Shift & ((1ull << Bits) - 1)); }
		static uint64 With(uint64 Key, int32 Shift, int32 Bits, int32 Value)
		{
			return (Key & ~(((1ull << Bits) - 1) << Shift)) | static_cast<uint64>(Value) << Shift;
		}

		/** How many tiles of a colour can come at a number ahead */
		int32 Ahead(uint64 Key, int32 Colour, int32 Number) const
		{
			return Number > Last ? 0 : Number == 14 ? Field(Key, KeptBits + Colour * 2, 2) : Places[Colour][Number].Num;
		}
		/** How many are there for runs at the number it stands at */
		int32 FreeHere(uint64 Key, int32 Colour, int32 Number) const
		{
			return Ahead(Key, Colour, Number) - Field(Key, SetBits + Colour * 2, 2);
		}

		void Run()
		{
			// No okey can stand for more than the highest number that has a tile of the hand near enough
			for (int32 Colour = 0; Colour < 4; ++Colour)
			{
				for (int32 Number = 1; Number <= 13; ++Number)
				{
					if (Places[Colour][Number].Num > 0)
					{
						OkeyTop = FMath::Max(OkeyTop, FMath::Min(Number + 2, 13));
						Total += Places[Colour][Number].Num * ScoreOf(Number, false);
					}
				}
			}
			Total += Okeys.Num * ScoreOf(OkeyTop, true);
			for (int32 Number = 1; Number <= Last; ++Number)
			{
				FindSets(Number);
			}
			States.Reserve(1024);
			// Plain: one tile over at first; 101: tiles worth eight. Twice as much each time, so that it never looks at far more than it has to.
			for (Limit = (bByTiles ? 1 : 8) * RealScore; !Try(); )
			{
				Limit = Least < MAX_int32 ? Least : Limit * 2;
			}
		}

		/** All ways that give away no more than Limit. True: the best one is among them. Least: what the best one that came to the end gives away */
		bool Try()
		{
			Least = MAX_int32;
			States.Reset();
			LayerBegin = 0;
			Slots.Init(INDEX_NONE, 1 << SlotBits);
			States.Add({ static_cast<uint64>(Okeys.Num) << OkeyBits, 0, INDEX_NONE, 0 });
			int32 Begin = 0;
			for (int32 Number = 1; Number <= Last; ++Number)
			{
				for (int32 Colour = -1; Colour < 4; ++Colour)
				{
					const int32 End = States.Num();
					LayerBegin = End;
					for (int32 i = Begin; i < End; ++i)
					{
						if (Colour < 0)
						{
							LaySets(i, Number);
						}
						else
						{
							GoOn(i, Colour, Number);
						}
					}
					Begin = End;
				}
			}
			for (int32 i = Begin; i < States.Num(); ++i)
			{
				const int32 Waste = States[i].Waste + Field(States[i].Key, OkeyBits, 2) * ScoreOf(OkeyTop, true);
				if (Waste < Least)
				{
					Least = Waste;
					Best = i;
				}
			}
			return Least <= Limit;
		}

		/** What can go into sets at a number: how many tiles of each colour (2 bits each) and how many okeys (2 bits) */
		void FindSets(int32 Number)
		{
			SetChoices[Number].Add(0);
			if (Number > 13)
			{
				return;
			}
			for (uint32 Choice = 1; Choice < 1u << 10; ++Choice)
			{
				int32 Count = Field(Choice, 8, 2), Most = 0;
				bool bThere = Count <= Okeys.Num;
				for (int32 c = 0; c < 4; ++c)
				{
					const int32 Num = Field(Choice, c * 2, 2);
					bThere &= Num <= Places[c][Number].Num;
					Count += Num;
					Most = FMath::Max(Most, Num);
				}
				const int32 NumSets = (Count + 3) / 4;
				if (bThere && NumSets * 3 <= Count && Most <= NumSets)
				{
					SetChoices[Number].Add(Choice);
				}
			}
		}

		void LaySets(int32 From, int32 Number)
		{
			const FState State = States[From];
			const int32 OkeysLeft = Field(State.Key, OkeyBits, 2);
			for (const uint32 Choice : SetChoices[Number])
			{
				const int32 InOkeys = Field(Choice, 8, 2);
				int32 Left = OkeysLeft - InOkeys;
				for (int32 c = 0; c < 4 && Left >= 0; ++c)
				{
					// the short runs need their tile too
					const int32 Short = Field(State.Key, RunBits(c, 1), 3) + Field(State.Key, RunBits(c, 2), 3);
					Left -= FMath::Max(0, Short - (Ahead(State.Key, c, Number) - Field(Choice, c * 2, 2)));
				}
				if (Left >= 0)
				{
					uint64 Key = With(State.Key, OkeyBits, 2, OkeysLeft - InOkeys);
					Key |= static_cast<uint64>(Choice & 255) << SetBits;
					Keep(Key, State.Waste + InOkeys * OkeyWaste(Number), From, Choice);
				}
			}
		}

		/** One colour at one number */
		void GoOn(int32 From, int32 Colour, int32 Number)
		{
			const FState State = States[From];
			const int32 OkeysLeft = Field(State.Key, OkeyBits, 2);
			const int32 Ones = Field(State.Key, RunBits(Colour, 1), 3);
			const int32 Twos = Field(State.Key, RunBits(Colour, 2), 3);
			const int32 Longs = Field(State.Key, RunBits(Colour, 3), 3);
			const int32 Must = Ones + Twos;
			const int32 There = FreeHere(State.Key, Colour, Number);
			const uint64 Rest = With(With(State.Key, SetBits + Colour * 2, 2, 0), RunBits(Colour, 1), 9, 0);
			for (int32 Kept = 0; Kept <= (Number == 1 && Last == 14 ? There : 0); ++Kept)
			{
				const int32 Free = There - Kept;
				if (Kept > 0 && FMath::Max(0, Kept - Places[Colour][12].Num) + FMath::Max(0, Kept - Places[Colour][13].Num) > OkeysLeft)
				{
					break; // no 12-13 for them
				}
				const uint64 Base = Kept > 0 ? With(Rest, KeptBits + Colour * 2, 2, Kept) : Rest;
				// A tile that can make a long run longer always does: it costs nothing and binds nobody. And no run begins while a long one ends here:
				// the longer one is worth the same and does not need two more tiles.
				for (int32 More = FMath::Clamp(Free - Must, 0, Longs); Must + More <= Free + OkeysLeft; ++More)
				{
					const int32 OkeysUsed = FMath::Max(0, Must + More - Free);
					const int32 Okey = OkeysLeft - OkeysUsed;
					const int32 New = FMath::Max(0, More - Longs);
					const int32 Next = Ahead(Base, Colour, Number + 1), Next2 = Ahead(Base, Colour, Number + 2);
					if ((New > 0 && Number + 2 > Last) || (New + Ones > 0 && Number + 1 > Last))
					{
						break;
					}
					if (FMath::Max(0, New + Ones - Next) + FMath::Max(0, New - Next2) > Okey)
					{
						continue; // a short run would stay short
					}
					// More long runs than can go on make no difference
					const int32 Long = Number + 1 > Last ? 0 : FMath::Min(Twos + More - New, Next + Okey - New - Ones);
					uint64 Key = With(Base, OkeyBits, 2, Okey);
					Key |= static_cast<uint64>(New) << RunBits(Colour, 1) | static_cast<uint64>(Ones) << RunBits(Colour, 2) | static_cast<uint64>(Long) << RunBits(Colour, 3);
					Keep(Key, State.Waste + FMath::Max(0, Free - Must - More) * ScoreOf(Number, false) + OkeysUsed * OkeyWaste(Number), From,
						static_cast<uint32>(More) | static_cast<uint32>(Kept) << 4);
				}
			}
		}

		int32 ScoreOf(int32 Number, bool bOkey) const
		{
			return bByTiles ? RealScore - (bOkey ? OkeyLess : 0) : Number * RealScore + 1;
		}

		/** What an okey gives away there instead of standing for the highest number it could */
		int32 OkeyWaste(int32 Number) const { return bByTiles ? 0 : (OkeyTop - Number) * RealScore; }

		/** A state of the next step, if there is not already a better way to it */
		void Keep(uint64 Key, int32 Waste, int32 From, uint32 Choice)
		{
			if (Waste > Limit)
			{
				return;
			}
			int32& Slot = FindSlot(Key);
			if (Slot >= LayerBegin)
			{
				FState& Known = States[Slot];
				if (Waste < Known.Waste)
				{
					Known.Waste = Waste;
					Known.From = From;
					Known.Choice = Choice;
				}
				return;
			}
			Slot = States.Add({ Key, Waste, From, Choice });
			if ((States.Num() - LayerBegin) * 2 > Slots.Num())
			{
				++SlotBits;
				Slots.Init(INDEX_NONE, 1 << SlotBits);
				for (int32 i = LayerBegin; i < States.Num(); ++i)
				{
					FindSlot(States[i].Key) = i;
				}
			}
		}

		/** Where that state of this step is or would be; what earlier steps wrote there counts as empty */
		int32& FindSlot(uint64 Key)
		{
			const int32 Mask = Slots.Num() - 1;
			int32 At = static_cast<int32>(Key * 0x9E3779B97F4A7C15ull >> (64 - SlotBits));
			while (Slots[At] >= LayerBegin && States[Slots[At]].Key != Key)
			{
				At = (At + 1) & Mask;
			}
			return Slots[At];
		}

		bool bByTiles;
		int32 Last;
		FPlace Places[4][14];
		FPlace Okeys;
		TArray<FState> States;
		TArray<int32> Slots;
		/** by number; the 14 has none but "no set" */
		TArray<uint32> SetChoices[15];
		int32 SlotBits = 10;
		int32 LayerBegin = 0;
		int32 Best = 0;
		int32 OkeyTop = 0;
		/** What the hand would count if nothing stayed over */
		int32 Total = 0;
		int32 Limit = 0;
		int32 Least = 0;
	};

	/** By colour and number, the okeys last */
	void SortTiles(TArray<uint8>& Tiles, uint8 Indicator)
	{
		Tiles.Sort([Indicator](uint8 A, uint8 B)
		{
			const bool bOkeyA = RYOkey::IsOkey(A, Indicator), bOkeyB = RYOkey::IsOkey(B, Indicator);
			const uint8 FaceA = WorthFace(A, Indicator), FaceB = WorthFace(B, Indicator);
			return bOkeyA != bOkeyB ? bOkeyB : FaceA != FaceB ? FaceA < FaceB : A < B;
		});
	}

	/** Equal ones first, then an okey for each of the highest that are left (what stays in the hand counts), then the okeys with each other */
	void FindPairs(const TArray<uint8>& Hand, uint8 Indicator, TArray<TArray<uint8>>& OutGroups)
	{
		TArray<uint8> Sorted, Okeys, Single;
		for (const uint8 Tile : Hand)
		{
			if (WorthFace(Tile, Indicator) < RYOkey::FalseFace)
			{
				(RYOkey::IsOkey(Tile, Indicator) ? Okeys : Sorted).AddUnique(Tile);
			}
		}
		SortTiles(Sorted, Indicator);
		Okeys.Sort();
		for (int32 i = 0; i < Sorted.Num(); ++i)
		{
			if (i + 1 < Sorted.Num() && WorthFace(Sorted[i], Indicator) == WorthFace(Sorted[i + 1], Indicator))
			{
				OutGroups.Add({ Sorted[i], Sorted[i + 1] });
				++i;
			}
			else
			{
				Single.Add(Sorted[i]);
			}
		}
		Single.StableSort([Indicator](uint8 A, uint8 B) { return RYOkey::NumberOfFace(WorthFace(A, Indicator)) > RYOkey::NumberOfFace(WorthFace(B, Indicator)); });
		int32 NextOkey = 0;
		for (int32 i = 0; i < Single.Num() && NextOkey < Okeys.Num(); ++i)
		{
			OutGroups.Add({ Single[i], Okeys[NextOkey++] });
		}
		if (NextOkey + 1 < Okeys.Num())
		{
			OutGroups.Add({ Okeys[NextOkey], Okeys[NextOkey + 1] });
		}
	}

	/** Plain: fourteen tiles that are seven pairs */
	bool AreSevenPairs(const TArray<uint8>& Tiles, uint8 Indicator)
	{
		TArray<TArray<uint8>> Pairs;
		FindPairs(Tiles, Indicator, Pairs);
		return Tiles.Num() == 14 && Pairs.Num() == 7;
	}

	/** G-234, 101: all of these tiles in groups, nothing over. False: that is not possible */
	bool AllInGroups(const TArray<uint8>& Tiles, uint8 Indicator, bool bWithPairs, TArray<TArray<uint8>>& OutGroups)
	{
		OutGroups.Reset();
		if (bWithPairs)
		{
			FindPairs(Tiles, Indicator, OutGroups);
			return OutGroups.Num() * 2 == Tiles.Num();
		}
		const FSearch Search(ERYOkeyMode::Hundred, Tiles, Indicator, true);
		if (Tiles.Num() == 0 || Search.GetCovered() != Tiles.Num())
		{
			return Tiles.Num() == 0;
		}
		Search.GetGroups(OutGroups);
		return true;
	}

	/** How near two tiles are to being in the same run or set */
	int32 Nearness(uint8 FaceA, uint8 FaceB, bool bPlain)
	{
		const int32 A = RYOkey::NumberOfFace(FaceA), B = RYOkey::NumberOfFace(FaceB);
		if (RYOkey::ColourOfFace(FaceA) != RYOkey::ColourOfFace(FaceB))
		{
			return A == B ? 4 : 0;
		}
		int32 Apart = FMath::Abs(A - B);
		if (bPlain && FMath::Min(A, B) == 1)
		{
			Apart = FMath::Min(Apart, 14 - FMath::Max(A, B)); // the 1 after the 13
		}
		return Apart == 1 ? 4 : Apart == 2 ? 3 : 0;
	}
}

// ---------------------------------------------------------------- one player's own tiles

int32 FRYOkeyGame::SumOf(ERYOkeyMode InMode, const FGroup& Group, uint8 InIndicator)
{
	RYOkeyLocal::FReading Reading;
	return RYOkeyLocal::Read(InMode, Group, InIndicator, Reading) ? Reading.Sum : 0;
}

bool FRYOkeyGame::IsPair(const FGroup& Group, uint8 InIndicator)
{
	TArray<uint8> Real, Okeys;
	if (Group.Num() != 2 || !RYOkeyLocal::Split(Group, InIndicator, Real, Okeys))
	{
		return false;
	}
	return Real.Num() < 2 || RYOkeyLocal::WorthFace(Real[0], InIndicator) == RYOkeyLocal::WorthFace(Real[1], InIndicator);
}

bool FRYOkeyGame::Order(ERYOkeyMode InMode, FGroup& Group, uint8 InIndicator)
{
	RYOkeyLocal::FReading Reading;
	if (!RYOkeyLocal::Read(InMode, Group, InIndicator, Reading))
	{
		return false;
	}
	Group = MoveTemp(Reading.Tiles);
	return true;
}

void FRYOkeyGame::Arrange(ERYOkeyMode InMode, const TArray<uint8>& Hand, uint8 InIndicator, bool bWantPairs, TArray<FGroup>& OutGroups, TArray<uint8>& OutRest)
{
	TArray<FGroup> Found;
	TArray<uint8> Rest = Hand;
	if (bWantPairs)
	{
		RYOkeyLocal::FindPairs(Hand, InIndicator, Found);
	}
	else
	{
		RYOkeyLocal::FSearch(InMode, Hand, InIndicator).GetGroups(Found);
		// Runs by colour, then sets by number: the rack does not jump around when a hand changes a little
		struct FPlaced
		{
			int32 Place;
			FGroup Tiles;
		};
		TArray<FPlaced> Placed;
		for (const FGroup& Group : Found)
		{
			RYOkeyLocal::FReading Reading;
			if (RYOkeyLocal::Read(InMode, Group, InIndicator, Reading))
			{
				Placed.Add({ Reading.bRun ? Reading.Colour * 16 + Reading.Low : 64 + Reading.Low, MoveTemp(Reading.Tiles) });
			}
		}
		Placed.StableSort([](const FPlaced& A, const FPlaced& B) { return A.Place < B.Place; });
		Found.Reset();
		for (FPlaced& Group : Placed)
		{
			Found.Add(MoveTemp(Group.Tiles));
		}
	}
	for (const FGroup& Group : Found)
	{
		for (const uint8 Tile : Group)
		{
			Rest.RemoveSingle(Tile);
		}
	}
	RYOkeyLocal::SortTiles(Rest, InIndicator);
	OutGroups = MoveTemp(Found);
	OutRest = MoveTemp(Rest);
}

uint8 FRYOkeyGame::FindFinish(const TArray<uint8>& Fifteen, uint8 InIndicator)
{
	if (Fifteen.Num() != 15)
	{
		return RYOkey::Closed;
	}
	// Fourteen of the fifteen in groups is the least it takes; most hands end here
	const bool bGroups = RYOkeyLocal::FSearch(ERYOkeyMode::Plain, Fifteen, InIndicator).GetCovered() >= 14;
	uint8 Best = RYOkey::Closed;
	int32 BestWorth = 0;
	TArray<uint8> Others;
	for (int32 i = 0; i < Fifteen.Num(); ++i)
	{
		const int32 IfOkey = RYOkey::IsOkey(Fifteen[i], InIndicator) ? 2 : 0;
		if (BestWorth >= IfOkey + 2)
		{
			continue; // nothing better comes of it
		}
		Others = Fifteen;
		Others.RemoveAt(i);
		// Seven pairs count double as well
		const bool bPairsDo = RYOkeyLocal::AreSevenPairs(Others, InIndicator);
		if (bPairsDo || (bGroups && BestWorth < IfOkey + 1 && RYOkeyLocal::FSearch(ERYOkeyMode::Plain, Others, InIndicator).GetCovered() == 14))
		{
			Best = Fifteen[i];
			BestWorth = IfOkey + (bPairsDo ? 2 : 1);
		}
	}
	return Best;
}

bool FRYOkeyGame::CanFinish(ERYOkeyMode InMode, const TArray<uint8>& Hand, uint8 Tile, uint8 InIndicator, bool bOpened, bool bWithPairs, int32 MinSum)
{
	TArray<uint8> Others = Hand;
	if (Others.RemoveSingle(Tile) == 0)
	{
		return false;
	}
	if (InMode == ERYOkeyMode::Plain)
	{
		return Others.Num() == 14 && (RYOkeyLocal::AreSevenPairs(Others, InIndicator) || RYOkeyLocal::FSearch(InMode, Others, InIndicator).GetCovered() == 14);
	}
	TArray<FGroup> Groups;
	if (!RYOkeyLocal::AllInGroups(Others, InIndicator, bOpened && bWithPairs, Groups))
	{
		return false;
	}
	int32 Sum = 0;
	for (const FGroup& Group : Groups)
	{
		Sum += bOpened ? 0 : SumOf(InMode, Group, InIndicator);
	}
	return bOpened || Sum >= MinSum;
}

bool FRYOkeyGame::Fits(const FRYOkeyMeld& Meld, uint8 Tile, uint8 InIndicator, bool& bOutFront)
{
	bOutFront = false;
	bool bRun = false;
	int32 Low = 0;
	uint32 Colours = 0;
	const uint8 Face = RYOkeyLocal::WorthFace(Tile, InIndicator);
	if (Meld.bPair || Face >= RYOkey::FalseFace || !RYOkeyLocal::ReadLaid(Meld.Tiles, InIndicator, bRun, Low, Colours))
	{
		return false;
	}
	const bool bOkey = RYOkey::IsOkey(Tile, InIndicator);
	const int32 Number = RYOkey::NumberOfFace(Face);
	const uint32 Colour = 1u << RYOkey::ColourOfFace(Face);
	if (!bRun)
	{
		return Meld.Tiles.Num() == 3 && (bOkey || (Number == Low && (Colours & Colour) == 0));
	}
	const int32 High = Low + Meld.Tiles.Num() - 1;
	if (!bOkey && Colours != Colour)
	{
		return false;
	}
	if (High < 13 && (bOkey || Number == High + 1))
	{
		return true;
	}
	bOutFront = Low > 1 && (bOkey || Number == Low - 1);
	return bOutFront;
}

// ---------------------------------------------------------------- the game

bool FRYOkeyGame::Start(ERYOkeyMode InMode, int32 InPlayers, int32 First, TFunctionRef<uint32()> Random, const FRYOkeyPoints& InPoints)
{
	TArray<uint8> Tiles;
	Tiles.Reserve(RYOkey::NumTiles);
	for (uint8 t = 0; t < RYOkey::NumTiles; ++t)
	{
		Tiles.Add(t);
	}
	for (int32 i = Tiles.Num() - 1; i > 0; --i)
	{
		Tiles.Swap(i, RYOkeyLocal::Below(static_cast<uint32>(i + 1), Random));
	}
	return StartWith(InMode, InPlayers, First, Tiles, InPoints);
}

bool FRYOkeyGame::StartWith(ERYOkeyMode InMode, int32 InPlayers, int32 First, const TArray<uint8>& InTiles, const FRYOkeyPoints& InPoints)
{
	if (InPlayers < 2 || InPlayers > 4 || First < 0 || First >= InPlayers || InTiles.Num() != RYOkey::NumTiles)
	{
		return false;
	}
	bool bSeen[RYOkey::NumTiles] = {};
	for (const uint8 Tile : InTiles)
	{
		if (Tile >= RYOkey::NumTiles || bSeen[Tile])
		{
			return false;
		}
		bSeen[Tile] = true;
	}
	*this = FRYOkeyGame();
	Points = InPoints;
	Mode = InMode;
	Players = InPlayers;
	Turn = First;
	Stock = InTiles;
	for (int32 p = 0; p < Players; ++p)
	{
		TArray<uint8>& Hand = Hands[(First + p) % Players];
		for (int32 i = (Mode == ERYOkeyMode::Plain ? 14 : 21) + (p == 0 ? 1 : 0); i > 0; --i)
		{
			Hand.Add(Stock.Pop());
		}
	}
	Indicator = Stock.Pop();
	while (RYOkey::IsFalseJoker(Indicator)) // there are only two of them
	{
		Stock.Insert(Indicator, 0);
		Indicator = Stock.Pop();
	}
	if (Mode == ERYOkeyMode::Plain)
	{
		const uint8 Twin = static_cast<uint8>(Indicator < 52 ? Indicator + 52 : Indicator - 52);
		for (int32 p = 0; p < Players; ++p)
		{
			if (Hands[p].Contains(Twin))
			{
				IndicatorHolder = p;
			}
		}
		for (int32 p = 0; p < Players && IndicatorHolder >= 0; ++p)
		{
			Penalties[p] = p == IndicatorHolder ? 0 : Points.ShownIndicator;
		}
	}
	return true;
}

ERYOkeyNo FRYOkeyGame::DrawStock(int32 Player)
{
	if (!IsRunning() || Player != Turn)
	{
		return ERYOkeyNo::NotYourTurn;
	}
	if (!bMustDraw)
	{
		return ERYOkeyNo::AlreadyDrawn;
	}
	if (Stock.Num() == 0)
	{
		return ERYOkeyNo::NothingThere;
	}
	Hands[Player].Add(Stock.Pop());
	bMustDraw = false;
	return ERYOkeyNo::Yes;
}

ERYOkeyNo FRYOkeyGame::TakeLeft(int32 Player)
{
	if (!IsRunning() || Player != Turn)
	{
		return ERYOkeyNo::NotYourTurn;
	}
	if (!bMustDraw)
	{
		return ERYOkeyNo::AlreadyDrawn;
	}
	TArray<uint8>& Left = Discards[(Player + Players - 1) % Players];
	if (Left.Num() == 0)
	{
		return ERYOkeyNo::NothingThere;
	}
	const uint8 Tile = Left.Pop();
	Hands[Player].Add(Tile);
	bMustDraw = false;
	if (Mode == ERYOkeyMode::Hundred)
	{
		Taken = Tile;
	}
	return ERYOkeyNo::Yes;
}

ERYOkeyNo FRYOkeyGame::GiveBack(int32 Player)
{
	if (!IsRunning() || Player != Turn)
	{
		return ERYOkeyNo::NotYourTurn;
	}
	if (Taken == RYOkey::Closed)
	{
		return ERYOkeyNo::NothingThere;
	}
	if (bLaidThisTurn)
	{
		return ERYOkeyNo::UseTaken;
	}
	Hands[Player].RemoveSingle(Taken);
	Discards[(Player + Players - 1) % Players].Add(Taken);
	Taken = RYOkey::Closed;
	bMustDraw = true;
	return ERYOkeyNo::Yes;
}

ERYOkeyNo FRYOkeyGame::Open(int32 Player, const TArray<FGroup>& Groups)
{
	const ERYOkeyNo Now = MayAct(Player, ERYOkeyMode::Hundred);
	if (Now != ERYOkeyNo::Yes)
	{
		return Now;
	}
	if (Groups.Num() == 0)
	{
		return ERYOkeyNo::NotAGroup;
	}
	// Everything happens to copies until it is certain
	TArray<uint8> Hand = Hands[Player];
	TArray<FRYOkeyMeld> Table = Melds;
	int32 Sum = 0, NumPairs = 0;
	bool bAllGroups = true;
	for (const FGroup& Group : Groups)
	{
		for (const uint8 Tile : Group)
		{
			if (Hand.RemoveSingle(Tile) == 0)
			{
				return ERYOkeyNo::NotYours;
			}
		}
		FRYOkeyMeld& Meld = Table.AddDefaulted_GetRef();
		Meld.Owner = static_cast<uint8>(Player);
		Meld.Tiles = Group;
		Meld.bPair = IsPair(Group, Indicator);
		if (Meld.bPair)
		{
			++NumPairs;
			continue;
		}
		Sum += SumOf(Mode, Group, Indicator);
		bAllGroups &= Order(Mode, Meld.Tiles, Indicator);
	}
	const bool bWithPairs = bOpened[Player] ? bPairs[Player] : NumPairs > 0;
	if (!bAllGroups || NumPairs != (bWithPairs ? Groups.Num() : 0))
	{
		return ERYOkeyNo::NotAGroup;
	}
	if (!bOpened[Player] && (bWithPairs ? NumPairs < Points.OpenPairs : Sum < Points.OpenSum))
	{
		return ERYOkeyNo::TooLittle;
	}
	if (Hand.Num() == 0)
	{
		return ERYOkeyNo::KeepOne;
	}
	if (Taken != RYOkey::Closed && Hand.Contains(Taken) && !CanStillUse(Hand, Table, bWithPairs, Taken))
	{
		return ERYOkeyNo::UseTaken;
	}
	bOpened[Player] = true;
	bPairs[Player] = bWithPairs;
	Laid(Player, MoveTemp(Hand), MoveTemp(Table));
	return ERYOkeyNo::Yes;
}

ERYOkeyNo FRYOkeyGame::AddTo(int32 Player, int32 Meld, uint8 Tile)
{
	const ERYOkeyNo Now = MayAct(Player, ERYOkeyMode::Hundred);
	if (Now != ERYOkeyNo::Yes)
	{
		return Now;
	}
	if (!bOpened[Player])
	{
		return ERYOkeyNo::OpenFirst;
	}
	TArray<uint8> Hand = Hands[Player];
	if (Hand.RemoveSingle(Tile) == 0)
	{
		return ERYOkeyNo::NotYours;
	}
	bool bFront = false;
	if (!Melds.IsValidIndex(Meld) || !Fits(Melds[Meld], Tile, Indicator, bFront))
	{
		return ERYOkeyNo::DoesNotFit;
	}
	if (Hand.Num() == 0)
	{
		return ERYOkeyNo::KeepOne;
	}
	TArray<FRYOkeyMeld> Table = Melds;
	Table[Meld].Tiles.Insert(Tile, bFront ? 0 : Table[Meld].Tiles.Num());
	if (Taken != RYOkey::Closed && Tile != Taken && !CanStillUse(Hand, Table, bPairs[Player], Taken))
	{
		return ERYOkeyNo::UseTaken;
	}
	Laid(Player, MoveTemp(Hand), MoveTemp(Table));
	return ERYOkeyNo::Yes;
}

ERYOkeyNo FRYOkeyGame::Discard(int32 Player, uint8 Tile)
{
	const ERYOkeyNo Now = MayAct(Player, Mode);
	if (Now != ERYOkeyNo::Yes)
	{
		return Now;
	}
	if (!Hands[Player].Contains(Tile))
	{
		return ERYOkeyNo::NotYours;
	}
	if (Taken != RYOkey::Closed)
	{
		return ERYOkeyNo::UseTaken;
	}
	const bool bOkey = RYOkey::IsOkey(Tile, Indicator);
	const bool bFinish = Mode == ERYOkeyMode::Hundred && Hands[Player].Num() == 1;
	if (Mode == ERYOkeyMode::Hundred && !bFinish && (bOkey || FitsAnywhere(Tile)))
	{
		Penalties[Player] += Points.Penalty;
	}
	Hands[Player].RemoveSingle(Tile);
	Discards[Player].Add(Tile);
	if (bFinish)
	{
		Winner = Player;
		bDoubleFinish = bOkey || bPairs[Player] || !bOpenedBefore;
		bOver = true;
	}
	else if (Stock.Num() == 0)
	{
		bOver = true;
	}
	else
	{
		Turn = (Turn + 1) % Players;
		bMustDraw = true;
		bLaidThisTurn = false;
		bOpenedBefore = bOpened[Turn];
	}
	return ERYOkeyNo::Yes;
}

ERYOkeyNo FRYOkeyGame::Throw(int32 Player, uint8 Tile, bool& bOutFinished)
{
	bOutFinished = Finish(Player, Tile) == ERYOkeyNo::Yes;
	return bOutFinished ? ERYOkeyNo::Yes : Discard(Player, Tile);
}

ERYOkeyNo FRYOkeyGame::FinishHundred(int32 Player, uint8 Tile)
{
	const ERYOkeyNo Now = MayAct(Player, ERYOkeyMode::Hundred);
	if (Now != ERYOkeyNo::Yes)
	{
		return Now;
	}
	TArray<uint8> Others = Hands[Player];
	if (Others.RemoveSingle(Tile) == 0)
	{
		return ERYOkeyNo::NotYours;
	}
	TArray<FGroup> Groups;
	if (!RYOkeyLocal::AllInGroups(Others, Indicator, bPairs[Player], Groups))
	{
		return ERYOkeyNo::NotFinished;
	}
	// The same two moves as by hand, with the same rules; it counts only if both are allowed
	FRYOkeyGame After = *this;
	const ERYOkeyNo Laid = Groups.Num() > 0 ? After.Open(Player, Groups) : ERYOkeyNo::Yes;
	const ERYOkeyNo Thrown = Laid == ERYOkeyNo::Yes ? After.Discard(Player, Tile) : Laid;
	if (Thrown == ERYOkeyNo::Yes)
	{
		*this = MoveTemp(After);
	}
	return Thrown;
}

ERYOkeyNo FRYOkeyGame::Finish(int32 Player, uint8 Tile)
{
	if (Mode == ERYOkeyMode::Hundred)
	{
		return FinishHundred(Player, Tile);
	}
	const ERYOkeyNo Now = MayAct(Player, ERYOkeyMode::Plain);
	if (Now != ERYOkeyNo::Yes)
	{
		return Now;
	}
	TArray<uint8> Hand = Hands[Player];
	if (Hand.RemoveSingle(Tile) == 0)
	{
		return ERYOkeyNo::NotYours;
	}
	const bool bSevenPairs = RYOkeyLocal::AreSevenPairs(Hand, Indicator);
	TArray<FGroup> Groups;
	TArray<uint8> Rest;
	Arrange(Mode, Hand, Indicator, bSevenPairs, Groups, Rest);
	if (Rest.Num() > 0)
	{
		return ERYOkeyNo::NotFinished;
	}
	const bool bOkey = RYOkey::IsOkey(Tile, Indicator);
	Hands[Player] = MoveTemp(Hand);
	Discards[Player].Add(Tile);
	WinningGroups = MoveTemp(Groups);
	Winner = Player;
	bDoubleFinish = bOkey || bSevenPairs;
	bTwiceDouble = bOkey && bSevenPairs;
	bOver = true;
	return ERYOkeyNo::Yes;
}

bool FRYOkeyGame::UseTaken(int32 Player)
{
	const uint8 Tile = Taken;
	if (Tile == RYOkey::Closed || Player != Turn)
	{
		return false;
	}
	for (int32 m = 0; m < Melds.Num(); ++m)
	{
		if (AddTo(Player, m, Tile) == ERYOkeyNo::Yes)
		{
			return true;
		}
	}
	const TArray<uint8> Hand = Hands[Player];
	for (const uint8 A : Hand)
	{
		if (Open(Player, { { Tile, A } }) == ERYOkeyNo::Yes)
		{
			return true;
		}
		for (const uint8 B : Hand)
		{
			if (Open(Player, { { Tile, A, B } }) == ERYOkeyNo::Yes)
			{
				return true;
			}
		}
	}
	return false;
}

uint8 FRYOkeyGame::PickDiscard(int32 Player) const
{
	if (Player < 0 || Player >= Players || Hands[Player].Num() == 0)
	{
		return RYOkey::Closed;
	}
	const TArray<uint8>& Hand = Hands[Player];
	const bool bPlain = Mode == ERYOkeyMode::Plain;
	TArray<FGroup> Groups, Pairs;
	TArray<uint8> Rest, Single;
	Arrange(Mode, Hand, Indicator, false, Groups, Rest);
	Arrange(Mode, Hand, Indicator, true, Pairs, Single);
	// What he collects: who has opened has decided that, the others go for pairs when they are nearly there and nothing else is
	bool bForPairs = bPairs[Player];
	if (!bOpened[Player])
	{
		int32 Sum = 0;
		for (const FGroup& Group : Groups)
		{
			Sum += SumOf(Mode, Group, Indicator);
		}
		bForPairs = bPlain ? Pairs.Num() >= 5 && Pairs.Num() * 2 > Hand.Num() - Rest.Num() : Pairs.Num() >= Points.OpenPairs - 1 && Sum < Points.OpenSum;
	}
	const TArray<uint8>& Loose = bForPairs ? Single : Rest;

	uint8 Best = Hand[0];
	int32 BestWorth = MIN_int32;
	// First what stands alone. Only when that is nothing, or costs a penalty: the tiles in groups (each of them is a search of its own)
	for (int32 n = 0; n < Hand.Num() * 2 && (n < Hand.Num() || BestWorth < -1000000); ++n)
	{
		const int32 i = n % Hand.Num();
		const uint8 Tile = Hand[i];
		if (Loose.Contains(Tile) != (n < Hand.Num()))
		{
			continue;
		}
		const uint8 Face = RYOkeyLocal::WorthFace(Tile, Indicator);
		const int32 Number = RYOkey::NumberOfFace(Face);
		int32 Worth = 0; // of throwing it away
		if (RYOkey::IsOkey(Tile, Indicator))
		{
			Worth = -100000000;
		}
		else
		{
			if (!bPlain && FitsAnywhere(Tile))
			{
				Worth -= 50000000;
			}
			if (!Loose.Contains(Tile))
			{
				// It is in a group: what the hand loses without it
				Worth -= 1000000;
				if (!bForPairs)
				{
					TArray<uint8> Others = Hand;
					Others.RemoveAt(i);
					Worth += RYOkeyLocal::FSearch(Mode, Others, Indicator).GetScore() - 1000000;
				}
			}
			else if (!bForPairs)
			{
				for (const uint8 Other : Hand)
				{
					if (Other != Tile && !RYOkey::IsOkey(Other, Indicator))
					{
						Worth -= RYOkeyLocal::Nearness(Face, RYOkeyLocal::WorthFace(Other, Indicator), bPlain) * (Loose.Contains(Other) ? 200 : 100);
					}
				}
			}
			// 101: high numbers help to open, afterwards they only cost
			Worth += bPlain ? 0 : bOpened[Player] ? Number : -Number;
		}
		if (Worth > BestWorth)
		{
			BestWorth = Worth;
			Best = Tile;
		}
	}
	return Best;
}

int32 FRYOkeyGame::GetPoints(int32 Player) const
{
	if (Player < 0 || Player >= Players)
	{
		return 0;
	}
	if (Mode == ERYOkeyMode::Plain)
	{
		const int32 Loss = Winner < 0 || Winner == Player ? 0 : bTwiceDouble ? Points.DoubleWin * 2 : bDoubleFinish ? Points.DoubleWin : Points.Win;
		return -Loss - Penalties[Player];
	}
	if (!bOver)
	{
		return Penalties[Player];
	}
	int32 Sum = 0;
	if (Player == Winner)
	{
		Sum = Points.Finish;
	}
	else if (!bOpened[Player])
	{
		Sum = Points.NotOpened;
	}
	else
	{
		for (const uint8 Tile : Hands[Player])
		{
			Sum += RYOkey::IsOkey(Tile, Indicator) ? Points.OkeyLeft : RYOkey::NumberOfFace(RYOkeyLocal::WorthFace(Tile, Indicator));
		}
		Sum *= bPairs[Player] ? 2 : 1;
	}
	return Sum * (bDoubleFinish ? 2 : 1) + Penalties[Player];
}

ERYOkeyNo FRYOkeyGame::MayAct(int32 Player, ERYOkeyMode InMode) const
{
	if (!IsRunning() || Player != Turn || Mode != InMode)
	{
		return ERYOkeyNo::NotYourTurn;
	}
	return bMustDraw ? ERYOkeyNo::DrawFirst : ERYOkeyNo::Yes;
}

bool FRYOkeyGame::FitsAnywhere(uint8 Tile) const
{
	bool bFront = false;
	return Melds.ContainsByPredicate([&](const FRYOkeyMeld& Meld) { return Fits(Meld, Tile, Indicator, bFront); });
}

bool FRYOkeyGame::CanStillUse(const TArray<uint8>& Hand, const TArray<FRYOkeyMeld>& Table, bool bWithPairs, uint8 Tile) const
{
	bool bFront = false;
	if (Hand.Num() >= 2 && Table.ContainsByPredicate([&](const FRYOkeyMeld& Meld) { return Fits(Meld, Tile, Indicator, bFront); }))
	{
		return true;
	}
	for (int32 i = 0; i < Hand.Num(); ++i)
	{
		if (bWithPairs)
		{
			if (Hand.Num() >= 3 && IsPair({ Tile, Hand[i] }, Indicator))
			{
				return true;
			}
			continue;
		}
		for (int32 k = 0; k < i && Hand.Num() >= 4; ++k)
		{
			if (SumOf(Mode, { Tile, Hand[i], Hand[k] }, Indicator) > 0)
			{
				return true;
			}
		}
	}
	return false;
}

void FRYOkeyGame::Laid(int32 Player, TArray<uint8>&& Hand, TArray<FRYOkeyMeld>&& Table)
{
	Hands[Player] = MoveTemp(Hand);
	Melds = MoveTemp(Table);
	bLaidThisTurn = true;
	if (!Hands[Player].Contains(Taken))
	{
		Taken = RYOkey::Closed;
	}
}
