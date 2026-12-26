#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "GameFramework/Actor.h"
#include "Sports/SportsMatchRules.h"
#include "SportsScoreboard.generated.h"

class AAI_GuardPatrol;
class ACH_Prisoner;
class APlayerState;
class ASportsBall;
class USoundAttenuation;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;
class UWBP_SportsHUD;

/** What somebody asks for in the window; Value: which one of the choices */
UENUM()
enum class ERYMatchAsk : uint8
{
	/** Value: the team, 0 red, 1 blue */
	Join,
	Leave,
	/** Value: how many */
	SizeRed,
	SizeBlue,
	Style,
	Target,
	Minutes,
	Start,
	Stop,
	ResetScore
};

/** What the referee tells everybody */
UENUM()
enum class ERYMatchNews : uint8
{
	Called,
	Begins,
	GoesOn,
	/** Number: the points */
	Basket,
	Dunk,
	Goal,
	NotCleared,
	NotAtRing,
	Out,
	/** Number: the yellow cards he has now */
	Foul,
	Penalty,
	RedCard,
	KeeperTooLong,
	Steal,
	Block,
	/** G-188: behind the news of the basket or goal */
	Assist,
	/** G-188: too far with the ball without a bounce */
	Travel,
	GoldenNext,
	Ends,
	Cancelled
};

USTRUCT()
struct FRYMatchPlayer
{
	GENERATED_BODY()

	UPROPERTY()
	TObjectPtr<APlayerState> Who;

	UPROPERTY()
	uint8 Team = 0;

	UPROPERTY()
	uint8 Points = 0;

	UPROPERTY()
	uint8 Yellow = 0;

	/** After a red card he is back at this time (the server's clock) */
	UPROPERTY()
	double BackAt = 0.0;
};

/** The match as everybody sees it */
USTRUCT()
struct FRYMatchState
{
	GENERATED_BODY()

	UPROPERTY()
	ERYMatchPhase Phase = ERYMatchPhase::Gathering;

	UPROPERTY()
	FRYMatchSetup Setup;

	UPROPERTY()
	TArray<FRYMatchPlayer> Players;

	/** The ball is this team's for now, -1 = who gets it first */
	UPROPERTY()
	int8 Turn = INDEX_NONE;

	/** Basketball: the ball has to go out behind the arc first */
	UPROPERTY()
	bool bTakeOut = false;

	/** 0 red, 1 blue, 2 level */
	UPROPERTY()
	uint8 Winner = 2;

	/** The clock runs out then (the server's time); while the play stands still Left counts */
	UPROPERTY()
	double EndsAt = 0.0;

	UPROPERTY()
	float Left = 0.f;

	/** The countdown is over then */
	UPROPERTY()
	double StartsAt = 0.0;
};

/** The ground a match is played on. X: across it, towards the board; Y: along it */
struct FRYSportsField
{
	FTransform At;
	/** To the painted lines */
	FVector2D Half = FVector2D::ZeroVector;
	bool bKnown = false;
};

/**
 * G-151, G-179: a scoreboard of the dorm yard with everything that hangs on it: the two numbers, the window in which a match is made ([F]), the
 * match itself and its referee, the guard of the dorm. AFootballScoreboard and ABasketballScoreboard know their field and what counts there.
 *
 * Everything is decided on the server; a client only asks (UCOMP_Sports::Server_AskMatch). Without a match the board just counts.
 */
UCLASS(Abstract)
class ROCKETYARD_API ASportsScoreboard : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ASportsScoreboard();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void Tick(float DeltaSeconds) override;

	/** Server: both boards */
	static void SpawnAll(UWorld* World);
	static ASportsScoreboard* Find(const UWorld* World, ERYSport Sport);

	/** The match he plays in, from the call for the referee until the end (every machine) */
	static ASportsScoreboard* MatchOf(const ACH_Prisoner* Prisoner);

	/** Server: he has struck the ball out of the shooter's hand / taken it from somebody */
	void NoteBlock(ACH_Prisoner* By);
	void NoteSteal(ACH_Prisoner* By);
	bool AreOpponents(const ACH_Prisoner* A, const ACH_Prisoner* B) const;

	/** Every machine: may he take (bHands) or kick this ball now? Why: what to tell him */
	static bool MayPlay(const ACH_Prisoner* Prisoner, const ASportsBall* Ball, bool bHands, FString* Why = nullptr);
	/** Server: he has taken, kicked, thrown it */
	static void NotePlayed(const ACH_Prisoner* Prisoner, const ASportsBall* Ball);
	/** Server: he has knocked somebody about */
	static void NoteShove(const ACH_Prisoner* By, const ACH_Prisoner* Hit);

	virtual ERYSport GetSport() const PURE_VIRTUAL(ASportsScoreboard::GetSport, return ERYSport::Football;);

	/** Server. Who, how far and how often: UCOMP_Sports::Server_AskMatch */
	void ServerAsk(ACH_Prisoner* Prisoner, ERYMatchAsk Ask, uint8 Value);

	const FRYMatchState& GetMatch() const { return Match; }
	int32 GetScore(int32 Team) const { return Score[Team & 1]; }
	bool IsRunning() const { return Match.Phase != ERYMatchPhase::Gathering && Match.Phase != ERYMatchPhase::Over; }
	const FRYMatchPlayer* FindPlayer(const APlayerState* Who) const;
	int32 CountTeam(int32 Team) const;
	/** Seconds left on the clock */
	float GetClock() const;
	double ServerNow() const;
	/** Why it cannot begin; empty = it can */
	FString WhyNotStart() const;
	const FRYSportsField& GetField() const { return Field; }
	const FSportsMatchRow& GetRow() const { return FSportsMatchRow::Get(GetSport()); }
	ASportsBall* GetBall() const;

	// ---- the referee (AAI_GuardPatrol asks) ----
	bool WantsReferee() const { return Match.Phase != ERYMatchPhase::Gathering; }
	bool HasPlayer(const ACH_Prisoner* Prisoner) const;
	/** Where he should stand now, and what he looks at */
	void GetRefereePlace(FVector& OutStand, FVector& OutLook) const;

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Push; }
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYUse::Hold; }

	/** From the middle of the board to whoever uses it (cm) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Sports")
	float UseRange = 330.f;

	/** For pictures and tests: the numbers, and a match in this state with these people */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Sports")
	void Debug_Show(int32 Red, int32 Blue);
	/** "Playing 2:0 ball 1 referee 1" */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Sports")
	FString Debug_State() const;
	void Debug_Match(ERYMatchPhase Phase, const TArray<APlayerState*>& People);

protected:
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Sports")
	TObjectPtr<UStaticMeshComponent> Board;

	/** Red tens, red ones, blue tens, blue ones; each hangs on the rod of its window */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Sports")
	TArray<TObjectPtr<UStaticMeshComponent>> Cards;

	/** Red, blue */
	UPROPERTY(ReplicatedUsing = OnRep_Score)
	uint8 Score[2] = { 0, 0 };

	UPROPERTY(ReplicatedUsing = OnRep_Match)
	FRYMatchState Match;

	UFUNCTION()
	void OnRep_Score();
	UFUNCTION()
	void OnRep_Match();

	UFUNCTION(NetMulticast, Reliable)
	void Multicast_News(ERYMatchNews News, int8 Team, APlayerState* Who, uint8 Number);
	/** From the referee's mouth, or from the board while he is not here */
	UFUNCTION(NetMulticast, Reliable)
	void Multicast_Whistle(bool bLong, FVector_NetQuantize Where);

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Sports")
	float UseCooldown = 0.4f;

	/** From the edge of the field to the board (cm) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Sports")
	float FromField = 68.f;

	/** A card goes up on its rod, shows the next number, falls back and swings out (s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Sports")
	float CardUpSeconds = 0.2f;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Sports")
	float CardFallSeconds = 0.28f;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Sports|Sound")
	TObjectPtr<USoundBase> CheerSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Sports|Sound")
	TObjectPtr<USoundBase> CardSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Sports|Sound")
	TObjectPtr<USoundBase> ShortWhistle;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Sports|Sound")
	TObjectPtr<USoundBase> LongWhistle;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Sports|Sound")
	TObjectPtr<USoundAttenuation> LoudAttenuation;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Sports|Sound")
	TObjectPtr<USoundAttenuation> CardAttenuation;

	/** Tied round both upper arms of whoever plays: red, blue */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Sports")
	TObjectPtr<UStaticMesh> BandMeshes[2];

	// ---- the field, on every machine ----
	/** Fills Field; called again until it is known (the map may still be streaming in on a client) */
	virtual void FindField() {}
	/** Puts the board beside Middle; Y of Field runs along the side it stands at. FirstSide: tried before the other one */
	static ASportsScoreboard* SpawnBeside(UWorld* World, TSubclassOf<ASportsScoreboard> Class, const UPrimitiveComponent* Ground, const FVector& Along, const FVector& FirstSide);
	static bool FindGround(const UWorld* World, const FVector& At, FHitResult& Out, const AActor* Ignored = nullptr);
	/** The way to the middle of a goal or a ring to cheer at */
	virtual FVector GetCheerSpot(int32 Team) const { return Field.At.GetLocation(); }

	// ---- the match, on the server ----
	/** Every tick, match or not: what the ball has done */
	virtual void WatchBall(ASportsBall* Ball, float DeltaSeconds) {}
	/** It begins or goes on: the ball lies here */
	virtual FVector GetStartSpot() const { return Field.At.GetLocation(); }
	/** It has left the field at Where, played last by this team (-1: nobody). Whose ball it is now, and where */
	virtual void JudgeOut(const FVector& Where, int32 LastTeam, int32& OutTeam, FVector& OutSpot) const {}
	/** Somebody of this team was fouled there. True = a penalty */
	virtual bool JudgeFoul(const FVector& Where, int32 AgainstTeam, FVector& OutSpot) const { return false; }
	virtual bool IsKeeperAt(int32 Team, const FVector& Where) const { return true; }
	/** Players' hands on the ball need more than being on the field */
	virtual bool NeedsKeeper() const { return false; }

	int32 TeamOf(const ACH_Prisoner* Prisoner) const;
	/** The numbers go up by themselves while nobody plays a match */
	void CountFree(int32 Team, int32 Points);
	/** The core has counted: shows it, tells it, ends the match or stops the play. Next: whose ball it is then */
	void Scored(ERYMatchNews News, int32 Team, const ACH_Prisoner* Who, int32 Points, int32 Next);
	/** The play stands still for so long; then the ball lies on Spot for this team (-1: for everybody) */
	void StopPlay(float Seconds, int32 NextTeam, const FVector& Spot);
	void Whistle(bool bLong);
	void SignalReferee(uint8 Act, float Seconds);
	void Tell(const ACH_Prisoner* Prisoner, const TCHAR* Text) const;
	void Changed();

	FRYMatchCore Core;
	FRYSportsField Field;

private:
	struct FCard
	{
		uint8 Shown = 0;
		/** Since it began to go up (s); below 0 = it hangs still */
		float Time = -1.f;
	};

	uint8 WantedDigit(int32 Card) const;
	void ShowDigit(int32 Card, uint8 Digit);
	/** True while a card moves */
	bool SwingCards(float DeltaSeconds);

	// Server
	void TickMatch(float DeltaSeconds);
	void Begin(ACH_Prisoner* By);
	void Kickoff();
	void Resume();
	void End(int32 Winner, ERYMatchNews News);
	void CheckOut(ASportsBall* Ball, float DeltaSeconds);
	void CheckHands(ASportsBall* Ball, float DeltaSeconds);
	/** Whoever has left the game or the yard is out of his team */
	void DropGone(float DeltaSeconds);
	bool IsYardShut() const;
	/** Out of his hands, whoever has it, and to this spot */
	void PlaceBall(const FVector& Spot);
	bool HasReferee() const;

	// Every machine
	void TickBands();
	/** On either upper arm, as thick as it is */
	static FTransform GetBandPlace(const ACH_Prisoner* Who);
	void RemoveBands();
	/** The line at the top of the screen for who plays or stands near */
	void TickScreen();

	FCard CardStates[4];
	double NextUseTime = 0.0;

	double PhaseEnds = 0.0;
	int32 NextTurn = INDEX_NONE;
	FVector NextSpot = FVector::ZeroVector;
	double TurnEnds = 0.0;
	float OutFor = 0.f;
	float KeptFor = 0.f;
	bool bSuddenDeath = false;
	TMap<TWeakObjectPtr<APlayerState>, float> GoneFor;
	/** The first two who scored without a match */
	TWeakObjectPtr<ACH_Prisoner> FreeScorer[2];

	TWeakObjectPtr<AAI_GuardPatrol> Referee;
	mutable TWeakObjectPtr<ASportsBall> KnownBall;

	struct FBands
	{
		TWeakObjectPtr<ACH_Prisoner> Who;
		TWeakObjectPtr<UStaticMeshComponent> Arms[2];
		uint8 Team = 0;
	};
	TArray<FBands> Bands;

	UPROPERTY(Transient)
	TObjectPtr<UWBP_SportsHUD> Screen;

	friend class FRYSportsMatchTest;
	friend class ABasketballScoreboard;
};
