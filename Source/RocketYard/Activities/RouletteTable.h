// Rocket Yard - G-09: the roulette table on the casino ship (one zero), for everybody who stands round it at once. The first chip
// starts the clock; then the ball rolls.
// G-168: everybody at the table has the same still view: the cloth while chips are laid, the wheel while the ball runs, the cloth again when it is paid.
// The mouse moves a pointer over the cloth; on a line, a corner or the edge of a street lies a chip for two, four or three numbers. Every player has chips
// of his own colour, and a board beside the wheel keeps the last numbers.
//   RouletteTable.cpp        the server and the wheel
//   RouletteTable_Look.cpp   chips, frames and the board, on every machine
//   RouletteTable_Local.cpp  view, pointer, keys and help of the player at the table
#pragma once

#include "CoreMinimal.h"
#include "Activities/CasinoGame.h"
#include "Activities/RouletteBets.h"
#include "RouletteTable.generated.h"

class UTextRenderComponent;

UENUM()
enum class ERoulettePhase : uint8
{
	/** no chip on the table */
	Open,
	Bets,
	Spin,
	/** the number is known, the croupier sweeps and pays */
	Result
};

/** G-168: one player of this table. He stays in the list when he steps back: his colour and his last bet are still his when he returns. */
USTRUCT()
struct FRoulettePlayer
{
	GENERATED_BODY()

	UPROPERTY() TObjectPtr<ACH_Prisoner> Who;
	/** Which of the NumPaints colours his chips have */
	UPROPERTY() uint8 Paint = 0;
	/** He stands at the table */
	UPROPERTY() bool bHere = false;
	/** He waits for nothing more */
	UPROPERTY() bool bReady = false;
	/** What the last round's bet was worth: [R] lays it again */
	UPROPERTY() int32 LastStake = 0;
	UPROPERTY() TArray<FRYRoulettePile> Piles;

	/** G-153, server only: whose chips these are, also when his body is gone */
	FCasinoPayee Payee;
	/** Server only */
	TArray<FRYRoulettePile> Before;
};

USTRUCT()
struct FRouletteShown
{
	GENERATED_BODY()

	UPROPERTY() ERoulettePhase Phase = ERoulettePhase::Open;
	UPROPERTY() uint8 Round = 0;
	/** Where the ball lies or will lie. Known to the clients from the start of the spin, when no chip can move any more. */
	UPROPERTY() uint8 Number = 0;
	UPROPERTY() double SpinAt = -100.0;
	/** Server time: the bets close, the result is known, the table is free again */
	UPROPERTY() double PhaseEnd = 0.0;
	UPROPERTY() TArray<FRoulettePlayer> Players;
	/** G-168: the numbers of the last rounds, the newest first */
	UPROPERTY() TArray<uint8> Last;
};

UCLASS()
class ROCKETYARD_API ARouletteTable : public ACasinoTable
{
	GENERATED_BODY()

public:
	ARouletteTable();

	static constexpr int32 NumPaints = 8;
	/** So many numbers hang on the board */
	static constexpr int32 NumTags = 12;

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void BeginPlay() override;
	virtual FText GetInteractPrompt_Implementation() const override;

	/** Choice: RYRouletteBets. Whether he works here, how far and how often is checked before (URYTactileComponent::Server_StationChoice) */
	virtual void TactileServerChoice(APC_PrisonerController* PC, int32 Choice) override;
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) override;
	virtual void TactileLocalBegin(ACH_Prisoner* Prisoner) override;
	virtual void TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim) override;
	virtual void TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual bool TactileLocalLook(ACH_Prisoner* Prisoner, const FVector2D& Move) override;
	virtual bool TactileLocalScroll(ACH_Prisoner* Prisoner, int32 Up) override;
	virtual bool TactileLocalKey(ACH_Prisoner* Prisoner, const FKey& Key) override;
	virtual bool TactilePointer(FVector& OutAt) const override;
	virtual void TactileLocalEnd(ACH_Prisoner* Prisoner) override;
	virtual bool TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const override;

	/** Tests: "phase round number piles total pointed" */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	FString GetTestState() const;
	/** Tests: the middle of a field in the world */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	FVector GetFieldSpot(int32 Field) const;
	/** Tests: the local player's pointer goes to the middle of a field, or to the wheel (OnWheel) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	void PointForTest(int32 Field);
	/** Tests: where the eye of the view over the cloth or at the wheel is, in the world */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	FVector GetViewSpot(bool bWheel) const;
	/** Tests: what is on the board, the newest number first */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	TArray<uint8> GetBoardNumbers() const { return BoardNumbers; }
	/** Tests, server: as if these had come in the last rounds, the newest first */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	void SetLastNumbersForTest(const TArray<uint8>& Numbers);

protected:
	virtual void ServerUse(APC_PrisonerController* Player, ACH_Prisoner* Prisoner) override;
	virtual bool TickGame(float DeltaSeconds) override;
	virtual void ServerCutShort() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	UPROPERTY(ReplicatedUsing = OnRep_Shown)
	FRouletteShown Shown;
	UFUNCTION() void OnRep_Shown();

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> Rotor;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> Ball;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> Dolly;
	UPROPERTY() TObjectPtr<USoundBase> RollSound;
	UPROPERTY() TObjectPtr<USoundBase> DropSound;

	// ---- G-168: the board with the last numbers, and the frames round the numbers a chip would play for
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> BoardWood;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TArray<TObjectPtr<UStaticMeshComponent>> BoardKnobs;
	/** The tags on it: big chips with a number */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UInstancedStaticMeshComponent> TagMesh;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TArray<TObjectPtr<UTextRenderComponent>> TagTexts;
	/** Everything round and flat: rails, nails, the enamel of the tags, the players' buttons */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UInstancedStaticMeshComponent> RoundMesh;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UInstancedStaticMeshComponent> BarMesh;

private:
	// ---- server
	void ServerTick();
	void ServerSpin();
	void ServerSettle();
	/** The ship casts off or the night is over: chips that still lie there go back. Why: the first words of what is told */
	void ServerClose(const TCHAR* Why);
	/** Nobody has a chip or is ready any more */
	void ServerSweep();
	/** His entry; whoever has none gets one, with a colour nobody else has */
	FRoulettePlayer& PlayerOf(ACH_Prisoner* Prisoner);
	void Publish();
	static RYRouletteBets::FLaw HouseLaw();

	// ---- every machine
	void PlaceWheel(double Now);
	/** True: something is still moving */
	bool DrawTable(double Now);
	void DrawBoard(double Now);
	/** The croupier pays: chips jump up at the number, and whoever has won hears it */
	void Cheer() const;
	/** How the wheel stood when this round began */
	static float WheelStart(int32 Round);
	FVector OwnerSide(const ACH_Prisoner* Who) const;
	uint8 SeenRound = 0;
	ERoulettePhase SeenPhase = ERoulettePhase::Open;
	int32 BallHits = 0;
	int32 SoundStep = 0;

	/** What one instanced mesh shows: put together anew every frame, handed on only when something is different */
	struct FDrawn
	{
		TArray<FTransform> At;
		/** NumLook each: the colour, its own light, how much it is metal (M_Casino_Tint) */
		TArray<float> Look;
		TArray<FTransform> ShownAt;
		TArray<float> ShownLook;

		void Add(const FTransform& Where, const FLinearColor& Paint, float Glow = 0.f, float Metal = 0.f);
		void Show(UInstancedStaticMeshComponent* Mesh);
	};
	static constexpr int32 NumLook = 5;
	FDrawn ChipsDrawn[NumChipKinds], TagsDrawn, RoundsDrawn, BarsDrawn;

	void DrawChip(int32 Value, const FVector& At, float Turn, const FLinearColor& Paint, float Glow = 0.f);
	/** How high it is */
	float DrawPile(const FRoulettePlayer& Whose, const FRYRoulettePile& Pile, const FVector& At);
	/** In as few chips as it takes, MaxHigh on each other; how many */
	int32 DrawAmount(int32 Amount, const FVector& At, const FLinearColor& Paint, int32 MaxHigh);
	void DrawFrame(const FBox2D& Box, float Glow);

	/** Chips that were just laid fall the last bit */
	struct FSeenPile
	{
		uint8 Paint = 0;
		uint8 Field = 0;
		int32 Num = 0;
		/** So many lay there before the last ones came, at this time */
		int32 Old = 0;
		double At = -10.0;
	};
	TArray<FSeenPile> SeenPiles;
	void NoteChips(bool bQuiet);
	/** How far the button of each colour is pushed */
	float ButtonsPushed[NumPaints] = {};

	TArray<uint8> BoardNumbers;
	double BoardSlideAt = -10.0;

	// ---- the local player
	/** The field pointed at, OnWheel, or none */
	static constexpr int32 OnWheel = 1000;
	int32 Pointed = INDEX_NONE;
	double SentTime = -10.0;
	/** How far the pointer is from the middle of the view over the cloth: right, up (tangents) */
	FVector2D Pointer = FVector2D::ZeroVector;
	bool bWasThirdPerson = false;
	/** Whoever stands on the near side of the table is left out of this player's picture: his head would be between the view and the cloth. Null: all are seen again */
	void ClearSight(const ACH_Prisoner* Prisoner);
	TArray<TWeakObjectPtr<AActor>> OutOfSight;
	TWeakObjectPtr<APlayerController> SightOf;
	double SightTime = 0.0;

	bool IsBetting() const { return Shown.Phase <= ERoulettePhase::Bets; }
	/** Server time: the ball lies still */
	bool BallLies(double Now) const;
	/** 0 the view over the cloth, 1 the one at the wheel */
	float WheelShare(double Now) const;
	const FRoulettePlayer* Mine() const;
	/** In the table's space: where the pointer's ray meets this height; false: it does not */
	bool PointerMeets(float Height, FVector& Out) const;
	void PointAt(const FVector& Spot);
	void ChooseChip(int32 Choice);
	void Send(int32 Choice);
};
