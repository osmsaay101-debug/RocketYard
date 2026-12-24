// Rocket Yard - G-09: what all games on the casino ship share. They stand on board (DT_CasinoGames: which game, where in the
// hull's space), sail with the ship and are open while it is moored at night. Every one is played in the world itself, in a
// tactile session; the server draws, takes the stakes and pays, the clients only send what was chosen and show what came out.
#pragma once

#include "CoreMinimal.h"
#include "Activities/PrisonMiniGameActor.h"
#include "Engine/DataTable.h"
#include "Tactile/RYTactileStation.h"
#include "CasinoGame.generated.h"

class ACasinoShipBase;
class UAnimSequence;
class UBoxComponent;
class UInstancedStaticMeshComponent;
class UPointLightComponent;
class USkeletalMesh;
class USkeletalMeshComponent;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;
enum class ERYProcSfx : uint8;

UENUM(BlueprintType)
enum class ECasinoGame : uint8
{
	Slot,
	Wheel,
	Blackjack,
	Roulette
};

/** DT_CasinoGames: one game on board. The places come from the model (SourceArt/Art/Ships/G50/Casino.json, "games"). */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FCasinoGameRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Casino") ECasinoGame Kind = ECasinoGame::Slot;
	/** In the hull's space: the floor behind a machine, the croupier's feet at a table */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Casino") FVector Place = FVector::ZeroVector;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Casino") float Yaw = 0.f;
};

/** DT_CasinoRules, row "Default": stakes and times */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FCasinoRulesRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Slot") TArray<int32> SlotStakes = { 5, 10, 25, 50 };
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Wheel") int32 WheelPrice = 25;
	/** Round the wheel, twice (the numbers are painted on SM_Casino_WheelRotor in this order) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Wheel") TArray<int32> WheelPrizes = { 10, 5, 50, 2, 20, 5, 100, 0 };
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Roulette") TArray<int32> RouletteChips = { 5, 10, 25, 50 };
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Roulette") int32 RouletteMaxPerField = 200;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Roulette") float RouletteBetSeconds = 18.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Blackjack") TArray<int32> BlackjackChips = { 10, 25, 50, 100 };
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Blackjack") int32 BlackjackMaxStake = 200;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Blackjack") float BlackjackBetSeconds = 12.f;
	/** The longest a turn may take; at a full table everybody gets his share of BlackjackRoundSeconds instead */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Blackjack") float BlackjackTurnSeconds = 15.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Blackjack") float BlackjackRoundSeconds = 64.f;
};

UCLASS(Abstract)
class ROCKETYARD_API ACasinoGame : public APrisonMiniGameActor, public IRYTactileStation
{
	GENERATED_BODY()

public:
	ACasinoGame();

	static const FCasinoRulesRow& Rules();
	/** Server: puts every game of DT_CasinoGames on the ship */
	static void SpawnAll(ACasinoShipBase& Ship);
	/** Which row of DT_CasinoGames this is; null while it has not arrived */
	const FCasinoGameRow* GetRow() const;

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** Who: the pawn of the controller that pressed the key. How far: CanPlay and the ship's own box. How often: each game's own clock. */
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Push; }

	virtual void TactileLocalBegin(ACH_Prisoner* Prisoner) override;
	virtual void TactileLocalEnd(ACH_Prisoner* Prisoner) override;
	virtual float TactileRange() const override { return PlayRange; }
	virtual bool TactilePutsToolAway() const override { return true; }
	virtual ERYStationScreen TactileScreen() const override { return ERYStationScreen::Money; }

	/** The croupier's own body and idle (tables only) */
	virtual void DressDealer(USkeletalMesh* Body, UAnimSequence* Idle) {}

	/** Night, and the ship is moored */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Casino")
	bool IsOpen() const;

	UPROPERTY(ReplicatedUsing = OnRep_Row, BlueprintReadOnly, Category = "RocketYard|Casino")
	FName Row;

protected:
	UFUNCTION() void OnRep_Row();

	/** Server: somebody who may play pressed [E] */
	virtual void ServerUse(APC_PrisonerController* Player, ACH_Prisoner* Prisoner) {}
	/** Every machine, only while something goes on; false: nothing left to do, the tick may rest */
	virtual bool TickGame(float DeltaSeconds) { return false; }
	void WakeUp() { SetActorTickEnabled(true); }

	/** The clock everybody shares */
	double ServerNow() const;
	/** Server: is he still in his session at this game */
	bool IsAt(const ACH_Prisoner* Prisoner) const;

	static int32 CoinsOf(const ACH_Prisoner* Prisoner);
	static bool TakeCoins(ACH_Prisoner* Prisoner, int32 Amount);
	static void PayCoins(ACH_Prisoner* Prisoner, int32 Amount);
	static void TellPrisoner(const ACH_Prisoner* Prisoner, const FString& Message, ENotifySeverity Severity = ENotifySeverity::Info);
	static FString NameOf(const ACH_Prisoner* Prisoner);

	/** Sound at a place in this actor's space */
	void PlayAt(USoundBase* Sound, ERYProcSfx Fallback, const FVector& Local, float Volume = 1.f, float Pitch = 1.f) const;
	UStaticMeshComponent* AddPart(const TCHAR* Name, const TCHAR* Mesh, const FVector& Place);

	template <typename T>
	static T* LoadCasinoAsset(const TCHAR* Path)
	{
		return LoadObject<T>(nullptr, Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
	}
	static USoundBase* CasinoSound(const TCHAR* Name);

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> InteractBox;

	/** The local player while he plays here */
	TWeakObjectPtr<ACH_Prisoner> LocalPlayer;
};

/** A table with a croupier and chips on it */
UCLASS(Abstract)
class ROCKETYARD_API ACasinoTable : public ACasinoGame
{
	GENERATED_BODY()

public:
	ACasinoTable();

	virtual void BeginPlay() override;
	virtual void DressDealer(USkeletalMesh* Body, UAnimSequence* Idle) override;

protected:
	static constexpr int32 NumChipKinds = 5;
	static constexpr float ChipHeight = 0.55f;

	/** Clients: chips are drawn anew each frame that something moves: AddStack for every pile, then ShowChips once */
	void AddStack(const FVector& At, int32 Amount, float Turn = 0.f);
	void ShowChips();

	/** The local player's next chip: an index into Values, or Values.Num() = takes chips back */
	int32 ChipChoice = 0;
	static FString ChipText(const TArray<int32>& Values, int32 Choice);

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<USkeletalMeshComponent> DealerMesh;

	/** The green lamp over the table, as at the dice tables */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UPointLightComponent> TableLight;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> ChipMeshes;

	UPROPERTY() TArray<TObjectPtr<USoundBase>> ChipSounds;
	UPROPERTY() TObjectPtr<USoundBase> SweepSound;
	UPROPERTY() TObjectPtr<USoundBase> WinSound;

	void ChipSound(const FVector& Local, float Volume = 0.8f) const;

private:
	TArray<FTransform> ChipsNow[NumChipKinds];
	TArray<FTransform> ChipsShown[NumChipKinds];
};
