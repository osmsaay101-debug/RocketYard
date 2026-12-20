// Rocket Yard - G-41: the simple monsters of the tunnel mine.
//   Rat:  runs at the nearest prisoner, bites, and now and then snatches an iron ore and flees with it.
//   Bat:  sleeps on the ceiling; digging noise, a light on it or someone right below wakes it. A light in its face drives it off.
//   Crab: looks like a boulder until somebody comes close. Slow, hits hard; its shell shrugs off blows from the front.
// The server thinks and moves them; the other machines only see the replicated act and play its clip.
#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "Engine/DataTable.h"
#include "GameFramework/Character.h"
#include "MineCreature.generated.h"

class ACH_Prisoner;
class ATunnelMine;
class UAnimSequence;
class UDataTable;
class USoundBase;
class UStaticMeshComponent;

UENUM(BlueprintType)
enum class EMineCreatureType : uint8
{
	Rat,
	Bat,
	Crab
};

UENUM()
enum class EMineCreatureAct : uint8
{
	Sleep,
	Wake,
	Idle,
	Move,
	Attack,
	Dead
};

/** What a creature does now; Serial makes the same act start again (a second bite) */
USTRUCT()
struct FMineCreatureActState
{
	GENERATED_BODY()

	UPROPERTY() EMineCreatureAct Act = EMineCreatureAct::Sleep;
	UPROPERTY() uint8 Serial = 0;
};

/** Tuning of one kind (DT_MineCreatures, rows "Rat", "Bat", "Crab") */
USTRUCT(BlueprintType)
struct FMineCreatureRow : public FTableRowBase
{
	GENERATED_BODY()

	/** Pickaxe blows it takes */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Creature") float Health = 2.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Creature") float Damage = 8.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Creature") float MoveSpeed = 420.f;
	/** How far (along the tunnels) it notices a prisoner */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Creature") float NoticeCm = 1500.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Creature") float AttackRangeCm = 120.f;
	/** Length of the attack and the moment the bite lands */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Creature") float AttackSeconds = 0.7f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Creature") float BiteAtSeconds = 0.35f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Creature") float PauseSeconds = 0.9f;
	/** Ground speed the walking clip was made for (its play rate follows the real speed) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Creature") float ClipSpeed = 420.f;
};

/** Plays one clip and blends over from the last one. Built in C++ so there is no Animation Blueprint to merge. */
UCLASS(Transient, NotBlueprintable)
class ROCKETYARD_API UMineCreatureAnim : public UAnimInstance
{
	GENERATED_BODY()

public:
	void Play(UAnimSequence* NewClip, bool bNewLoop, float NewBlendSeconds, bool bRestart);
	/** Play rate of the current clip */
	float Rate = 1.f;

	UPROPERTY(Transient) TObjectPtr<UAnimSequence> Clip;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> LastClip;
	bool bLoop = true;
	bool bLastLoop = true;
	float Time = 0.f;
	float LastTime = 0.f;
	/** 0 = only the last clip, 1 = only the current one */
	float Blend = 1.f;
	float BlendSeconds = 0.15f;

protected:
	virtual void NativeUpdateAnimation(float DeltaSeconds) override;
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override;
};

UCLASS(NotBlueprintable)
class ROCKETYARD_API AMineCreature : public ACharacter
{
	GENERATED_BODY()

public:
	AMineCreature();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** Server, before FinishSpawning */
	void Setup(EMineCreatureType InType, ATunnelMine* InMine);

	/** Server: a blow with a hand tool */
	void TakeToolHit(ACH_Prisoner* Attacker, const FVector& HitLoc);
	/** Server: killed outright (the ceiling came down on it) */
	void Crush();
	/** Server: digging noise; may wake a bat */
	void HearNoise(const FVector& Loc);

	bool IsDead() const { return ActState.Act == EMineCreatureAct::Dead; }
	EMineCreatureType GetCreatureType() const { return Type; }

	/** Capsule half height of a kind; the spawner needs it to put it on the ground */
	static float HalfHeightOf(EMineCreatureType InType);

	/** Dresses the creature in an editor world and holds a clip at a time, for pictures */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	void Debug_PoseForEditorPicture(EMineCreatureType InType, FName ClipName, float AtSeconds);

protected:
	UPROPERTY(ReplicatedUsing = OnRep_Type) EMineCreatureType Type = EMineCreatureType::Rat;
	UPROPERTY(ReplicatedUsing = OnRep_Act) FMineCreatureActState ActState;
	/** The rat has an ore in its mouth */
	UPROPERTY(ReplicatedUsing = OnRep_Loot) bool bHasLoot = false;

	UFUNCTION() void OnRep_Type();
	UFUNCTION() void OnRep_Act();
	UFUNCTION() void OnRep_Loot();

	/** 0 = flinch, 1 = blow glanced off the shell */
	UFUNCTION(NetMulticast, Unreliable) void Multicast_Hit(FVector_NetQuantize Loc, uint8 Kind);
	UFUNCTION(NetMulticast, Unreliable) void Multicast_Bite(ACH_Prisoner* Victim);

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Creature") TObjectPtr<UStaticMeshComponent> LootMesh;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DataTables") TObjectPtr<UDataTable> CreatureTable;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Creature") TObjectPtr<USoundBase> HitSound;
	/** Loaded for this kind by Dress() */
	UPROPERTY(Transient) TMap<FName, TObjectPtr<UAnimSequence>> Clips;

private:
	void Dress();
	const FMineCreatureRow& Row() const;
	UMineCreatureAnim* Anim() const;
	void PlayAct(float BlendSeconds);
	void SetAct(EMineCreatureAct NewAct, bool bAgain = false);
	void Die(ACH_Prisoner* Killer);
	void Think(float DeltaSeconds);
	void MoveTowards(const FVector& Goal, float SpeedFactor = 1.f);
	void FaceTo(const FVector& Loc, float DeltaSeconds, float DegreesPerSecond);
	void Bite();
	/** A push; a flying bat keeps flying (LaunchCharacter would drop it to its feet) */
	void Shove(const FVector& Velocity, bool bOverrideZ);
	ACH_Prisoner* FindTarget() const;
	/** A prisoner whose flashlight shines on this creature from closer than MaxCm */
	ACH_Prisoner* FindLightOnMe(float MaxCm) const;
	void Cry(float Volume = 1.f) const;

	TWeakObjectPtr<ATunnelMine> Mine;
	TWeakObjectPtr<ACH_Prisoner> Target;
	float HealthLeft = 1.f;
	float ActTime = 0.f;
	float SinceBite = 99.f;
	float ThinkIn = 0.f;
	float FleeLeft = 0.f;
	float NextCry = 0.f;
	float FlinchLeft = 0.f;
	float Wobble = 0.f;
	bool bBitten = false;
	bool bDressed = false;
	EMineCreatureType DressedAs = EMineCreatureType::Rat;
	FVector FleeGoal = FVector::ZeroVector;
};
