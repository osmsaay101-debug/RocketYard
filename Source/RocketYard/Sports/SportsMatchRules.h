// Rocket Yard — G-179: what a match in the dorm yard is, and who has scored what. No actors here: ASportsScoreboard tells the core what happened
// on the field, the core says what it is worth (RocketYard.SportsMatch tests it).

#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "SportsMatchRules.generated.h"

UENUM()
enum class ERYSport : uint8
{
	Football,
	Basketball
};

UENUM()
enum class ERYMatchStyle : uint8
{
	/** Who has the target first */
	ToScore,
	/** Who has more when the time is over; the next one wins when it is level */
	ToTime,
	/** One decides */
	Golden,
	/** Basketball: only what goes in from the hand at the ring counts */
	Dunks,
	Num UMETA(Hidden)
};

UENUM()
enum class ERYMatchPhase : uint8
{
	/** The teams are being made */
	Gathering,
	/** The guard is on his way */
	Calling,
	Countdown,
	Playing,
	/** After a goal, a foul, a ball in the out */
	Stopped,
	/** The result hangs there for a while */
	Over
};

/** How the ball went at the ring */
UENUM()
enum class ERYShot : uint8
{
	Throw,
	Layup,
	Dunk
};

/** What is chosen in the window */
USTRUCT()
struct FRYMatchSetup
{
	GENERATED_BODY()

	/** Red, blue; blue may be 0: he plays alone */
	UPROPERTY()
	uint8 Size[2] = { 1, 1 };

	UPROPERTY()
	ERYMatchStyle Style = ERYMatchStyle::ToScore;

	/** Which of FSportsMatchRow::Targets and ::Minutes */
	UPROPERTY()
	uint8 Target = 1;

	UPROPERTY()
	uint8 Minutes = 1;
};

/** DT_SportsMatch, rows "Football" and "Basketball" */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FSportsMatchRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Match")
	int32 MostPerTeam = 4;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Match")
	TArray<int32> Targets = { 3, 5, 10 };

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Match")
	TArray<int32> Minutes = { 2, 4, 7 };

	/** A match to a score is over after this long all the same (minutes) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Match")
	int32 LongestMinutes = 12;

	/** So long the players wait for the guard; then it begins without him (s) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Match")
	float RefereeWait = 30.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Match")
	float CountdownSeconds = 3.f;

	/** The result can be read for so long */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Match")
	float ResultSeconds = 9.f;

	/** The play stands still after a goal or a basket / after a foul or a ball in the out */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Match")
	float ScoreStop = 2.5f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Match")
	float FoulStop = 3.f;

	/** The ball belongs to one team for so long after that */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Match")
	float TurnSeconds = 7.f;

	/** The ball is out this far behind the lines (cm), after so long (s) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Match")
	float OutMargin = 60.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Match")
	float OutSeconds = 0.8f;

	/** The second yellow card is a red one: so long he may not touch the ball */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Match")
	float RedCardSeconds = 45.f;

	/** Further from the board than this he has left the match after a while (cm, s) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Match")
	float GoneRange = 5000.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Match")
	float GoneSeconds = 20.f;

	// ---- football ----

	/** Hands are allowed this near to the middle of the own goal, for so long */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Football")
	float KeeperRange = 520.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Football")
	float KeeperSeconds = 7.f;

	// ---- basketball ----

	/** The arc on the ground, from under the middle of the ring (cm); behind it a throw is worth 3 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Basketball")
	float Arc = 490.f;

	/** [E] at whoever has the ball: how near (cm), how likely, how much more likely while he runs, and the pause after a miss (s) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Basketball")
	float StealRange = 170.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Basketball")
	float StealChance = 0.35f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Basketball")
	float StealRunning = 0.25f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Basketball")
	float StealRest = 1.2f;

	// ---- G-188: passes, the bounce, the shot ----

	/** A pass reaches this far (cm); an opponent this near to its way covers the team-mate */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Pass")
	float PassRange = 3200.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Pass")
	float PassCover = 130.f;

	/** The one who gave the pass gets the assist when it goes in within this time (s) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Pass")
	float AssistSeconds = 8.f;

	/** Between two calls for the ball (s) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Pass")
	float CallRest = 2.5f;

	/** Out of the hand, on the ground, back in the hand (s) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Basketball")
	float BounceSeconds = 0.55f;

	/** How much more likely the ball is taken from him while it is not in his hands */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Basketball")
	float StealBounce = 0.25f;

	/** In a match nobody goes further than this with the ball without a bounce (cm); 0 = as far as he likes */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Basketball")
	float TravelRange = 750.f;

	/** An opponent this near before the thrower (cm) puts the throw off by up to so many degrees */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Basketball")
	float ContestRange = 210.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Basketball")
	float ContestSpread = 4.f;

	static const FSportsMatchRow& Get(ERYSport Sport);
};

/** Server: the score and whose ball it is */
struct ROCKETYARD_API FRYMatchCore
{
	enum class EBasket : uint8
	{
		Counts,
		/** The ball has changed hands and was not taken out behind the arc */
		NotCleared,
		/** ERYMatchStyle::Dunks */
		NotAtRing
	};

	ERYSport Sport = ERYSport::Football;
	FRYMatchSetup Setup;
	int32 Score[2] = { 0, 0 };
	/** The target (or 0) and how long it goes (s) */
	int32 Target = 0;
	float Length = 0.f;

	/** Basketball: the team that had the ball last, -1 = nobody yet; and whether it may score */
	int32 Had = INDEX_NONE;
	bool bCleared = true;

	void Begin(ERYSport InSport, const FRYMatchSetup& InSetup, const FSportsMatchRow& Row);

	/** What cannot be played becomes what can */
	static FRYMatchSetup Clean(ERYSport Sport, FRYMatchSetup In, const FSportsMatchRow& Row);

	/** Somebody of this team holds the ball, behind the arc or not */
	void Holds(int32 Team, bool bBehindArc);
	/** The ball is given to a team at a place from where it may score */
	void Give(int32 Team);

	/** What a ball through the ring is worth */
	int32 Worth(ERYShot Shot, bool bBehindArc) const;
	EBasket Basket(int32 Team, ERYShot Shot, bool bBehindArc, int32& OutPoints);
	/** A football over this side's line: the other side has one more */
	int32 Goal(int32 Side);

	/** Red 0, blue 1, 2 = nobody (level). False: it goes on */
	bool IsDecided(bool bTimeIsUp, int32& OutWinner) const;

	bool IsAlone() const { return Setup.Size[1] == 0; }
};
