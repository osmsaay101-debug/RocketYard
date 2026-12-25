// Rocket Yard - G-153: the rules of an arm wrestling match, without a world: the table runs them on the server and the
// test lets bots play them against each other (RocketYard.ArmWrestle.Rules).
#pragma once

#include "CoreMinimal.h"
#include "ArmWrestleRules.generated.h"

/**
 * Every number of a match in one place. The idea: pushing fast is a surge, stronger than a calm pace but only for a moment;
 * whoever goes on after it has a spent arm. So: push in bursts, brace while the other surges, strike as his surge ends.
 */
USTRUCT(BlueprintType)
struct FRYArmWrestleNumbers
{
	GENERATED_BODY()

	/** The hands lock: 3, 2, 1. Nothing pressed in this time counts */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Clock")
	float CountSeconds = 2.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Clock")
	float FightSeconds = 15.f;

	/** How long the pinned hands stay down before anybody may ask for another round */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Clock")
	float ResultSeconds = 1.6f;

	/** After the end both have this long to want another round */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Clock")
	float RematchSeconds = 8.f;

	/** The clock ran out this close to even: a draw, both stakes go back */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Clock")
	float DrawBalance = 0.02f;

	/** One press of a fresh arm moves the hands this much of the way (1 = a pin) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Push")
	float PushPerPress = 0.055f;

	/** Presses beyond this do not count: nobody is faster by hand */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Push")
	float MaxPressesPerSecond = 11.f;

	/** From this pace on (presses a second, smoothed) a side surges, until it falls below SurgeOffRate */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Surge")
	float SurgeOnRate = 5.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Surge")
	float SurgeOffRate = 3.5f;

	/** How fast the pace follows the presses, seconds */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Surge")
	float RateSmoothing = 0.4f;

	/** Presses of a surge land this much */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Surge")
	float SurgePush = 1.2f;

	/** A surge that is not let go in time spends the arm */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Surge")
	float SurgeMaxSeconds = 1.5f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Surge")
	float SpentSeconds = 1.2f;

	/** Presses of a spent arm land this much */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Surge")
	float SpentPush = 0.2f;

	/** A push against a braced arm lands this much, and costs the pusher BraceTire times the grip */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Brace")
	float BraceFactor = 0.25f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Brace")
	float BraceTire = 1.5f;

	/** Grip a brace costs a second: a little more than comes back, so nobody can hide behind it */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Brace")
	float BraceGripPerSecond = 0.45f;

	/** Braced for at least this long of a surge: the first press within CounterSeconds of its end is a counter-move */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Brace")
	float CounterHeldSeconds = 0.25f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Brace")
	float CounterSeconds = 0.9f;

	/** What a counter-move moves the hands */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Brace")
	float CounterPush = 0.25f;

	/** F5-09: grip spent per press, and what comes back in a second: more than about 7 presses a second wear it out */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Grip")
	float GripPerPress = 0.05f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Grip")
	float GripBackPerSecond = 0.36f;

	/** An arm without grip still pushes this much */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Grip")
	float TiredPush = 0.25f;

	/** The grip ran out: the arm slips back and does nothing for a while */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Grip")
	float CrampSeconds = 2.5f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Grip")
	float CrampSlip = 0.2f;
};

/** One match between side 0 and side 1, from "push!" to the pin. A mask's bit i is side i. */
struct FRYArmWrestleMatch
{
	/** +1: side 0 has pinned side 1, -1: the other way round */
	float Balance = 0.f;
	float Grip[2] = { 1.f, 1.f };
	/** Seconds of cramp left */
	float Cramp[2] = { 0.f, 0.f };
	uint8 BraceMask = 0;
	uint8 SurgeMask = 0;
	/** The arm is spent after a surge that was too long */
	uint8 SpentMask = 0;
	/** The next press of this side is a counter-move */
	uint8 CounterMask = 0;

	void Start(const FRYArmWrestleNumbers& InNumbers)
	{
		*this = FRYArmWrestleMatch();
		N = InNumbers;
	}

	/** One press; bBracing: the side holds its arm at this moment. True if it was a counter-move */
	bool Press(int32 Side, bool bBracing)
	{
		if (Side < 0 || Side > 1 || bBracing || Cramp[Side] > 0.f)
		{
			return false;
		}
		if (CounterFor[Side] > 0.f)
		{
			CounterFor[Side] = 0.f;
			CounterMask &= ~(1 << Side);
			Balance = FMath::Clamp(Balance + Sign(Side) * N.CounterPush, -1.f, 1.f);
			return true;
		}
		Pending[Side] = FMath::Min(Pending[Side] + 1.f, N.MaxPressesPerSecond);
		return false;
	}

	/** Braces: who holds the arm now */
	void Step(float DeltaSeconds, uint8 Braces)
	{
		BraceMask = Braces & 3;
		// small steps: a server that stutters plays the same match
		for (float Left = DeltaSeconds; Left > UE_KINDA_SMALL_NUMBER && !IsPinned();)
		{
			const float Dt = FMath::Min(Left, 1.f / 30.f);
			SmallStep(Dt);
			Left -= Dt;
		}
	}

	bool IsPinned() const { return FMath::Abs(Balance) >= 1.f; }

	/** Who is ahead: 0 / 1, -1 when it is a draw */
	int32 Leader() const { return FMath::Abs(Balance) < N.DrawBalance ? -1 : (Balance > 0.f ? 0 : 1); }

private:
	static float Sign(int32 Side) { return Side == 0 ? 1.f : -1.f; }

	void SmallStep(float Dt)
	{
		const float Alpha = 1.f - FMath::Exp(-Dt / FMath::Max(N.RateSmoothing, 0.01f));
		float Push[2] = { 0.f, 0.f };
		for (int32 i = 0; i < 2; ++i)
		{
			const bool bBraces = (BraceMask & (1 << i)) != 0;
			const bool bAgainstBrace = (BraceMask & (1 << (1 - i))) != 0;
			float Presses = FMath::Min(Pending[i], N.MaxPressesPerSecond * Dt);
			Pending[i] -= Presses;
			if (bBraces || Cramp[i] > 0.f)
			{
				Presses = Pending[i] = 0.f;
			}
			Cramp[i] = FMath::Max(0.f, Cramp[i] - Dt);
			Rate[i] += (Presses / Dt - Rate[i]) * Alpha;
			Grip[i] = FMath::Min(1.f, Grip[i] + (N.GripBackPerSecond - (bBraces ? N.BraceGripPerSecond : 0.f)) * Dt);
			const float Now = SpentFor[i] > 0.f ? N.SpentPush : (SurgeMask & (1 << i)) ? N.SurgePush : 1.f;
			Push[i] = Presses * Now * (N.TiredPush + (1.f - N.TiredPush) * FMath::Max(Grip[i], 0.f)) * (bAgainstBrace ? N.BraceFactor : 1.f);
			Grip[i] -= Presses * N.GripPerPress * (bAgainstBrace ? N.BraceTire : 1.f);
			if (Grip[i] <= 0.f)
			{
				Grip[i] = 0.f;
				if (Cramp[i] <= 0.f)
				{
					Cramp[i] = N.CrampSeconds;
					Balance -= Sign(i) * N.CrampSlip;
				}
			}
		}
		for (int32 i = 0; i < 2; ++i)
		{
			const int32 Opp = 1 - i;
			const uint8 Bit = 1 << i;
			SpentFor[i] = FMath::Max(0.f, SpentFor[i] - Dt);
			CounterFor[i] = FMath::Max(0.f, CounterFor[i] - Dt);
			const bool bWas = (SurgeMask & Bit) != 0;
			bool bNow = Cramp[i] <= 0.f && SpentFor[i] <= 0.f && Rate[i] >= (bWas ? N.SurgeOffRate : N.SurgeOnRate);
			if (bNow && !bWas)
			{
				SurgeFor[i] = 0.f;
				HeldFor[Opp] = 0.f; // a new surge: hold against this one
				CounterFor[Opp] = 0.f;
			}
			if (bNow)
			{
				SurgeFor[i] += Dt;
				HeldFor[Opp] += (BraceMask & (1 << Opp)) ? Dt : 0.f;
				if (SurgeFor[i] >= N.SurgeMaxSeconds)
				{
					bNow = false;
					SpentFor[i] = N.SpentSeconds;
				}
			}
			if (bWas && !bNow && HeldFor[Opp] >= N.CounterHeldSeconds)
			{
				CounterFor[Opp] = N.CounterSeconds;
			}
			SurgeMask = bNow ? (SurgeMask | Bit) : (SurgeMask & ~Bit);
		}
		SpentMask = CounterMask = 0;
		for (int32 i = 0; i < 2; ++i)
		{
			SpentMask |= SpentFor[i] > 0.f ? (1 << i) : 0;
			CounterMask |= CounterFor[i] > 0.f && Cramp[i] <= 0.f ? (1 << i) : 0;
		}
		Balance = FMath::Clamp(Balance + (Push[0] - Push[1]) * N.PushPerPress, -1.f, 1.f);
	}

	FRYArmWrestleNumbers N;
	/** Presses not used yet, the smoothed pace */
	float Pending[2] = { 0.f, 0.f };
	float Rate[2] = { 0.f, 0.f };
	/** How long the surge lasts, how long the arm is still spent, how long this side has braced through the other's surge, the
	 *  time left for the counter-move */
	float SurgeFor[2] = { 0.f, 0.f };
	float SpentFor[2] = { 0.f, 0.f };
	float HeldFor[2] = { 0.f, 0.f };
	float CounterFor[2] = { 0.f, 0.f };
};
