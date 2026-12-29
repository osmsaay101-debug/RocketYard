#include "Player/COMP_PrisonerTools.h"
#include "WorkStations/BrakeCart.h"
#include "WorkStations/CaveOddity.h"
#include "Activities/ClubStage.h"
#include "Activities/DormCanteen.h"
#include "Activities/DormFixture.h"
#include "Activities/GymStation.h"
#include "Activities/SeatedGameTable.h"
#include "Escape/RocketCargo.h"
#include "Escape/RocketChair.h"

#include "Player/CH_Prisoner.h"
#include "Player/RYFirstPersonHands.h"
#include "Player/RYHandPoses.h"

#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_Stamina.h"
#include "Sports/COMP_Sports.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "AIController.h"
#include "Animation/AnimSequence.h"
#include "Animation/SeatGrips.h"
#include "Camera/CameraComponent.h"
#include "Cave/CaveCarvableWall.h"
#include "Cave/CaveDiggableGrid.h"
#include "Cave/CaveEmbeddedFindActor.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Net/UnrealNetwork.h"
#include "UObject/ConstructorHelpers.h"
#include "WorkStations/CaughtSeaActor.h"
#include "WorkStations/ChoppableTree.h"
#include "WorkStations/FishingBobber.h"
#include "WorkStations/MineElevator.h"
#include "WorkStations/MineOreNode.h"
#include "WorkStations/VoxelMineGrid.h"
#include "WorkStations/TunnelMine.h"
#include "WorkStations/Tuktuk.h"
#include "WorkStations/DailyCave.h" // G-43
#include "WorkStations/ToolBench.h"
#include "Cave/CaveRubbleBlocker.h" // G-268
#include "WorkStations/ToolStand.h" // G-150
#include "WorkStations/DailyLabyrinthMine.h" // G-42
#include "AI_And_Events/MineCreature.h"
#include "WorkStations/RYWorkCoopSubsystem.h"
#include "Animation/RYAnimNotify_ToolContact.h"
#include "Tactile/RYTactileComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/PlayerController.h"
#include "Player/RYBentRod.h"
#include "Player/RYImpactCameraShake.h"
#include "Player/COMP_ChainSaw.h"
#include "Player/COMP_FishingNet.h"
#include "Player/COMP_Smoking.h"
#include "WorkStations/FishingNet.h"
#include "Player/COMP_SoilVacuum.h"
#include "Tactile/RYTactileFX.h"

namespace RYPrisonerTools
{
	struct FHeldToolSetup
	{
		FVector Grip;        // Point on the handle that sits in the fist, in tool space
		float BodyScale;     // Tool scale in the body's hand
		float ViewScale;     // Tool scale in the owner's first-person view
		FVector ViewGrip;    // Where the fist sits in camera space
		FVector ViewElbow;   // The first-person forearm leaves the fist toward this point (camera space)
		FVector OtherGrip;   // G-55: where the left hand holds on, in tool space; the rod: zero, it turns the reel's crank
		FVector OtherElbow;  // G-167: the left forearm comes from here (camera space)
		float Thick;         // G-167: radius of the handle in the body's hand (cm); 0 = the flat handle of a machine
		float Roll;          // G-167: degrees each fist sits turned about the handle, see FRYToolHold
		float OtherRoll;
	};

	constexpr int32 NumHeldTools = 8;
	const FHeldToolSetup HeldToolSetups[NumHeldTools] = {
		{ FVector(0.f, 0.f, 20.f),    0.65f, 0.34f, FVector(43.f, 21.f, -17.f), FVector(4.f, 34.f, -40.f), FVector(0.f, 0.f, 45.f), FVector(28.f, -4.f, -46.f), 3.1f, 22.f, 22.f }, // Pick
		{ FVector(0.f, 0.f, 20.f),    0.65f, 0.34f, FVector(43.f, 21.f, -17.f), FVector(4.f, 34.f, -40.f), FVector(0.f, 0.f, 45.f), FVector(28.f, -4.f, -46.f), 3.1f, 22.f, 22.f }, // Axe (G-91)
		{ FVector(0.f, 0.f, 20.f),    0.70f, 0.34f, FVector(43.f, 21.f, -17.f), FVector(4.f, 34.f, -40.f), FVector::ZeroVector, FVector(22.f, -30.f, -40.f), 3.3f, 22.f, 0.f }, // Rod
		// G-01: the forearm rises from below the view (it ran out sideways to the right edge before)
		{ FVector(0.f, 0.f, 6.5f),    0.68f, 0.44f, FVector(38.f, 18.f, -17.f), FVector(34.f, 52.f, -36.f), FVector::ZeroVector, FVector(34.f, -52.f, -36.f), 3.2f, 0.f, 0.f }, // Flashlight
		{ FVector::ZeroVector,        1.00f, 0.50f, FVector(27.f, 14.f, -17.f), FVector(-2.f, 30.f, -38.f), FVector(25.f, -15.5f, 3.f), FVector(14.f, -44.f, -30.f), 0.f, 10.f, 10.f }, // SoilVacuum (G-83): real size, the right fist is its origin
		{ FVector::ZeroVector,        1.00f, 0.50f, FVector(26.f, 17.f, -21.f), FVector(-2.f, 30.f, -38.f), FVector(22.f, -1.f, 16.f), FVector(22.f, -44.f, -40.f), 0.f, 10.f, 30.f }, // ChainSaw (G-84): the same
		{ FVector::ZeroVector,        1.00f, 0.50f, FVector(28.f, 15.f, -12.5f), FVector(2.f, 32.f, -38.f), FVector::ZeroVector, FVector(2.f, -32.f, -38.f), 2.f, 0.f, 0.f }, // slot 7: nothing (G-116 took the sickle)
		{ FVector::ZeroVector,        1.00f, 0.50f, FVector(30.f, 13.f, -10.f), FVector(2.f, 32.f, -38.f), FVector::ZeroVector, FVector(6.f, -26.f, -42.f), 2.45f, 12.f, 12.f }, // Throw net (G-87): the same; one hand, on the rope both
	};

	/** G-167: how a blow looks in the own view, as ways and turns from where the tool rests: back first, then down on it at SwingContactTime, then home again */
	struct FBlow
	{
		FVector BackLoc, HitLoc;
		FRotator BackTurn, HitTurn;
	};
	const FBlow DigBlow = { FVector(-2.f, -5.f, 11.f), FVector(15.f, -13.f, 5.f), FRotator(34.f, 0.f, 0.f), FRotator(-66.f, -12.f, 4.f) };   // lifted, and down on what he looks at
	const FBlow ChopBlow = { FVector(-2.f, -4.f, 10.f), FVector(13.f, -15.f, 4.f), FRotator(28.f, 8.f, 12.f), FRotator(-50.f, -38.f, -44.f) }; // the axe slantwise into the trunk
	const FBlow CastBlow = { FVector(-8.f, 0.f, 6.f), FVector(9.f, -2.f, -3.f), FRotator(32.f, 0.f, 0.f), FRotator(-26.f, -4.f, 0.f) };
	const FBlow HookBlow = { FVector(3.f, 0.f, -2.f), FVector(-5.f, 1.f, 5.f), FRotator(-6.f, 0.f, 0.f), FRotator(24.f, 0.f, 0.f) };       // the rod is torn up when the fish bites
	const FBlow NetBlow = { FVector(-10.f, 6.f, 8.f), FVector(17.f, -9.f, 4.f), FRotator(-28.f, 22.f, 18.f), FRotator(-50.f, -20.f, -10.f) }; // the net flies out of a wide turn
	const FBlow DrawBlow = { FVector::ZeroVector, FVector(-4.f, 2.f, -17.f), FRotator::ZeroRotator, FRotator(-34.f, 0.f, -8.f) }; // only its way home: the tool comes up from below
	/** Part of the way to the contact that he takes back, and seconds until the tool is home again */
	constexpr float BlowBack = 0.42f;
	constexpr float BlowHome = 0.30f;

	// Grip frame under the palm relative to the RightHand bone (+Z toward the thumb, +X along the knuckles).
	// The imported skeleton carries a x100 bone scale, hence the tiny offset and the 0.01 scale.
	const FName RightHandBone(TEXT("RightHand"));
	// G-55: only for bodies that still have the old finger bones; the new hand's grip comes from its own bones and pose.
	const FTransform OldHandGrip(FQuat(0.40571f, -0.35477f, -0.56961f, 0.62055f).GetNormalized(),
		FVector(-0.041553f, -0.105708f, -0.080088f), FVector(0.01f));

	FTransform BodyHandGrip(const ACH_Prisoner* Prisoner)
	{
		const USkeletalMesh* Body = Prisoner->GetMesh() ? Prisoner->GetMesh()->GetSkeletalMeshAsset() : nullptr;
		FTransform Grip;
		return FRYHandRig::BodyGrip(Body, Grip) ? Grip : OldHandGrip;
	}

	/** The middle of the knob on the crank of SM_Tool_Reel_L1..5 */
	const FVector ReelKnob(-6.f, 0.f, 11.2f);

	FVector ViewToolLocation(int32 ToolIdx, const FRotator& ToolRot)
	{
		const FHeldToolSetup& Setup = HeldToolSetups[ToolIdx];
		return Setup.ViewGrip - ToolRot.RotateVector(Setup.Grip * Setup.ViewScale);
	}
}

using namespace RYPrisonerTools;

UCOMP_PrisonerTools::UCOMP_PrisonerTools()
{
	PrimaryComponentTick.bCanEverTick = true;
	SetIsReplicatedByDefault(true);

	static ConstructorHelpers::FObjectFinder<UDataTable> UpgradeFinder(TEXT("/Game/Data/DT_ToolUpgrades.DT_ToolUpgrades"));
	UpgradeTable = UpgradeFinder.Object;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> FPArmFinder(TEXT("/Game/Art/Characters/Rigged/SM_Prisoner_V3_FPArm.SM_Prisoner_V3_FPArm"));
	if (FPArmFinder.Succeeded()) { FirstPersonArm_Shaft = FPArmFinder.Object; }
	static ConstructorHelpers::FObjectFinder<UStaticMesh> FPArmFlashFinder(TEXT("/Game/Art/Characters/Rigged/SM_Prisoner_V3_FPArm_Flash.SM_Prisoner_V3_FPArm_Flash"));
	if (FPArmFlashFinder.Succeeded()) { FirstPersonArm_Flashlight = FPArmFlashFinder.Object; }

	if (HasAnyFlags(RF_ClassDefaultObject)) // G-91: see GetToolMesh
	{
		auto AddLevels = [](const TCHAR* Name, TArray<TObjectPtr<UStaticMesh>>& Out)
		{
			for (int32 Level = 1; Level <= MaxToolLevel; ++Level)
			{
				const FString Path = FString::Printf(TEXT("/Game/Art/Tools/Levels/SM_Tool_%s_L%d.SM_Tool_%s_L%d"), Name, GetModelNumber(Level), Name, GetModelNumber(Level));
				Out.Add(ConstructorHelpers::FObjectFinder<UStaticMesh>(*Path).Object);
			}
		};
		for (const TCHAR* Name : { TEXT("Pick"), TEXT("Axe"), TEXT("Rod"), TEXT("Lamp") }) // the order of the enum
		{
			AddLevels(Name, ToolMeshes);
		}
		AddLevels(TEXT("Reel"), ReelMeshes);
		HookMesh = ConstructorHelpers::FObjectFinder<UStaticMesh>(TEXT("/Game/Art/Tools/Levels/SM_Rod_Dropper.SM_Rod_Dropper")).Object;
		BasketMesh = ConstructorHelpers::FObjectFinder<UStaticMesh>(TEXT("/Game/Art/Props/Goods/SM_Goods_CornBasket.SM_Goods_CornBasket")).Object;
	}

	static ConstructorHelpers::FObjectFinder<UAnimSequence> SwingFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_ToolSwing.Anim_Prisoner_V3_ToolSwing"));
	ToolSwingAnim = SwingFinder.Object;
	static ConstructorHelpers::FObjectFinder<UAnimSequence> DigFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Dig.Anim_Prisoner_V3_Dig"));
	DigSwingAnim = DigFinder.Object;
}

ACH_Prisoner* UCOMP_PrisonerTools::Prisoner() const
{
	return static_cast<ACH_Prisoner*>(GetOwner());
}

void UCOMP_PrisonerTools::BeginPlay()
{
	Super::BeginPlay();
	AddTickPrerequisiteActor(GetOwner()); // G-73: hands that hold on to something in the world need the place the eyes have now
	SwingContactTime = FMath::Clamp(URYAnimNotify_ToolContact::FindContactTime(ToolSwingAnim, SwingContactTime), 0.05f, 0.6f);
	// G-05: the dig clip's pick lands at frame 11 of 30 fps; played faster so the blow comes when the swing's would
	DigClipRate = FMath::Clamp(URYAnimNotify_ToolContact::FindContactTime(DigSwingAnim, 11.f / 30.f) / SwingContactTime, 0.5f, 3.f);
	if (Prisoner()->HasAuthority())
	{
		if (ToolLevels.Num() != NumLevels)
		{
			RestoreLevels({}); // everything starts at 1
		}
		RefreshOwnedTools(); // G-150: a guest who comes later finds the stands standing
	}
}

void UCOMP_PrisonerTools::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(UCOMP_PrisonerTools, EquippedToolSlot);
	DOREPLIFETIME(UCOMP_PrisonerTools, bFlashlightOn);
	DOREPLIFETIME(UCOMP_PrisonerTools, ActiveFishingBobber);
	DOREPLIFETIME(UCOMP_PrisonerTools, HeldFloppingFish);
	DOREPLIFETIME(UCOMP_PrisonerTools, ToolLevels);
	DOREPLIFETIME(UCOMP_PrisonerTools, OwnedTools);
}

void UCOMP_PrisonerTools::NoteLocalToolHit(AActor* Target, uint8 Kind, uint8 Streak)
{
	const UWorld* World = GetWorld();
	if (!Target || !World)
	{
		return;
	}
	const double Now = World->GetTimeSeconds();
	if (HudToolTarget.Get() == Target && Now - HudToolHitTime < 0.05)
	{
		return; // the same blow reported twice on this machine
	}
	HudToolTarget = Target;
	HudToolHitTime = Now;
	HudToolHitKind = Kind;
	HudToolHitStreak = Streak;
}

bool UCOMP_PrisonerTools::GetToolHudState(FRYTactileHudState& Out) const
{
	const UWorld* World = GetWorld();
	const ACH_Prisoner* Me = Cast<ACH_Prisoner>(GetOwner());
	if (!World || !Me)
	{
		return false;
	}
	const double Now = World->GetTimeSeconds();
	Out.Meters.Reserve(3);
	Out.Controls.Reserve(2);
	auto AddMeter = [&Out](const FText& Label, float Value, ERYTactileHudTone Tone, float ZoneMin, float ZoneMax, const FString& ValueText)
	{
		FRYTactileHudMeter& M = Out.Meters.AddDefaulted_GetRef();
		M.Label = Label;
		M.Value = FMath::Clamp(Value, 0.f, 1.f);
		M.ZoneMin = ZoneMin;
		M.ZoneMax = ZoneMax;
		M.Tone = Tone;
		M.ValueText = FText::FromString(ValueText);
	};
	auto SetStatus = [&Out](const FText& S, ERYTactileHudTone Tone)
	{
		Out.Status = S;
		Out.StatusTone = Tone;
	};
	auto AddControl = [&Out](const FText& Key, const FText& Action, bool bHighlight)
	{
		Out.Controls.Emplace(Key, Action, bHighlight);
	};

	// ---- a fish in the hand: the interaction card says what to do with it (G-158: once is enough)
	if (const ACaughtSeaActor* Fish = HeldFloppingFish.Get(); IsValid(Fish) && Fish->IsLivingFish())
	{
		return false;
	}

	// G-220: the rod and the net have no panel: signs beside the hands (the mouse, which way to pull it, how full), a word at most
	auto Sign = [&Out](ERYMouseSign Mouse, bool bNow, float Ring = -1.f)
	{
		Out.bSigns = true;
		Out.MouseSign = Mouse;
		Out.bSignNow = bNow;
		Out.SignRing = Ring;
	};
	auto Word = [&Out](const FText& Text, ERYTactileHudTone Tone)
	{
		Out.SignWord = Text;
		Out.SignTone = Tone;
	};

	// ---- fishing. G-158: the line, the rod and the water show how it stands; here is only what to do now
	if (EquippedToolSlot == 3)
	{
		// a bobber that is going (landed, snapped: hidden for its last moment) shows nothing more
		const AFishingBobber* Bobber = ActiveFishingBobber.Get();
		if (!IsValid(Bobber) || Bobber->IsHidden())
		{
			if (!bChargingCast)
			{
				return false;
			}
			Sign(ERYMouseSign::Left, CastChargeAlpha >= 0.95f, FMath::Clamp(CastChargeAlpha, 0.f, 1.f)); // full: let go
			return true;
		}
		if (Bobber->HasReachedLand())
		{
			return false; // G-197: on land there is nothing to lean against; the server says so in a moment
		}
		if (Bobber->IsReelingForDisplay())
		{
			const FFishFight& Fight = Bobber->GetFight();
			const EFishPhase Phase = Fight.GetPhase();
			if (Fight.GetRow().bStraightReel)
			{
				Sign(ERYMouseSign::Left, Bobber->ReelSpeed <= 0.02f); // G-177: junk: one button, nothing to lean against
				return true;
			}
			if (Phase == EFishPhase::Shore)
			{
				Sign(ERYMouseSign::Move, true);
				Out.HintArrow = FVector2D(0.0, 1.0); // out of the water with it
				return true;
			}
			const bool bReels = Bobber->ReelSpeed > 0.02f;
			if (bReels && (Bobber->LineTension > 0.75f || (Phase == EFishPhase::Run && Bobber->LineTension > 0.45f)))
			{
				Sign(ERYMouseSign::Move, false);
				Word(INVTEXT("Bırak!"), ERYTactileHudTone::Bad); // the line is about to go
				return true;
			}
			if (Phase == EFishPhase::Tell || Phase == EFishPhase::Run)
			{
				// against the fish; quiet as soon as he holds it
				Sign(ERYMouseSign::Move, Phase == EFishPhase::Tell || Fight.GetCounter() < 0.5f);
				Out.HintArrow = Fight.GetRun() == EFishRun::Deep ? FVector2D(0.0, 1.0) : FVector2D(Fight.GetRun() == EFishRun::Right ? -1.0 : 1.0, 0.0);
				return true;
			}
			Sign(ERYMouseSign::Left, !bReels); // it is tired or rests: reel in
			return true;
		}
		if (Bobber->BobberState == EFishingBobberState::Biting)
		{
			Sign(ERYMouseSign::Left, true);
			Word(INVTEXT("Çek!"), ERYTactileHudTone::Good);
			return true;
		}
		return false; // in the air or waiting: the float says it all
	}

	// ---- G-87: the throw net: the swing back, the wait, the pull
	if (EquippedToolSlot == UCOMP_FishingNet::ToolSlot)
	{
		const UCOMP_FishingNet* Hand = Me->GetFishingNet();
		const AFishingNet* Net = Hand->GetNet();
		if (!IsValid(Net))
		{
			const float Charge = Hand->GetCharge();
			Sign(ERYMouseSign::Left, Charge >= 0.95f, FMath::Clamp(Charge, 0.f, 1.f));
			return Charge > 0.f;
		}
		const int32 In = Net->GetNumCaught();
		switch (Net->GetPhase())
		{
		case EFishingNetPhase::Missed:
			Sign(ERYMouseSign::None, false);
			Word(INVTEXT("Karaya düştü"), ERYTactileHudTone::Bad);
			return true;
		case EFishingNetPhase::Soaking:
			Sign(ERYMouseSign::Left, false);
			Word(FText::FromString(FString::Printf(TEXT("%d av"), In)), ERYTactileHudTone::Good);
			return In > 0;
		case EFishingNetPhase::Hauled:
			Sign(ERYMouseSign::Left, !Hand->IsOn(), FMath::Clamp(Net->GetProgress(), 0.f, 1.f));
			return true;
		default:
			return false;
		}
	}

	// ---- the pickaxe: the last ore node this prisoner's own blow landed on (a few seconds)
	const AActor* Target = HudToolTarget.Get();
	const float SinceHit = static_cast<float>(Now - HudToolHitTime);
	if (!Target || EquippedToolSlot != 1 || SinceHit > 5.f || FVector::DistSquared(Target->GetActorLocation(), Me->GetActorLocation()) > FMath::Square(700.f))
	{
		return false;
	}
	const bool bFresh = SinceHit < 1.1f;

	if (const AMineOreNode* Ore = Cast<AMineOreNode>(Target))
	{
		const int32 MaxHits = FMath::Max(1, Ore->MaxHits);
		const int32 Left = FMath::Clamp(Ore->CurrentHits, 0, MaxHits);
		const float Health = static_cast<float>(Left) / MaxHits;
		Out.Title = INVTEXT("MADEN - CEVHER");
		Out.Subtitle = FText::FromString(FString::Printf(TEXT("%s: parlayan damara vur"), *Ore->OreDisplayName.ToString()));
		Out.Progress = Ore->bIsDepleted ? 1.f : 1.f - Health;
		Out.ProgressText = FText::FromString(FString::Printf(TEXT("%d/%d"), MaxHits - Left, MaxHits));
		AddMeter(INVTEXT("CEVHER"), Ore->bIsDepleted ? 0.f : Health, Health <= 0.4f ? ERYTactileHudTone::Good : ERYTactileHudTone::Neutral, -1.f, -1.f,
			FString::Printf(TEXT("%d vuruş"), Left));
		if (HudToolHitKind == 1 && HudToolHitStreak > 1)
		{
			AddMeter(INVTEXT("SERİ"), FMath::Min(1.f, HudToolHitStreak / 5.f), ERYTactileHudTone::Good, -1.f, -1.f, FString::Printf(TEXT("x%d"), HudToolHitStreak));
		}
		if (Ore->bIsDepleted || HudToolHitKind == 2)
		{
			SetStatus(INVTEXT("Parçalandı! Cevheri topla"), ERYTactileHudTone::Good);
		}
		else if (bFresh && HudToolHitKind == 1)
		{
			SetStatus(HudToolHitStreak > 1 ? INVTEXT("Güçlü vuruş! Seri!") : INVTEXT("Güçlü vuruş!"), ERYTactileHudTone::Good);
		}
		else if (bFresh)
		{
			SetStatus(INVTEXT("Sıradan vuruş - damara nişan al"), ERYTactileHudTone::Warn);
		}
		else
		{
			SetStatus(INVTEXT("Parlayan damarı bul"), ERYTactileHudTone::Neutral);
		}
		AddControl(RYMouse::Left(), INVTEXT("Kazmayla vur"), true);
		AddControl(RYMouse::Move(), INVTEXT("Parlayan damara nişan al"), false);
		return true;
	}

	// G-68: chopping a tree shows no menu
	return false;
}

void UCOMP_PrisonerTools::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

	// G-15: a knocked-down prisoner lets go of the fish (server)
	if (HeldFloppingFish && Prisoner()->bIsTased && GetOwner() && GetOwner()->HasAuthority())
	{
		HeldFloppingFish->DropFromHolder(Prisoner());
	}
	if (bFlashlightSwitchOn && !bFlashlightOn)
	{
		ServerRefreshLamp(); // G-168: a game keeps it dark; it comes back by itself, also when the table is gone from one moment to the next
	}
	// G-15: a cast being charged ends with the rod, a tase or a station worked by hand
	if (bChargingCast)
	{
		const URYTactileComponent* Tactile = Prisoner()->GetTactileComponent();
		if (EquippedToolSlot != 3 || Prisoner()->bIsTased || (Tactile && Tactile->GetActiveStation() != nullptr))
		{
			bChargingCast = false;
			CastChargeAlpha = 0.f;
		}
	}

	// The replicated attachment is the server's view; on every machine the catch belongs where this viewer expects it
	if (HeldFloppingFish && HeldFloppingFish->GetRootComponent() && HeldFloppingFish->GetRootComponent()->GetAttachParent() != GetCatchParent())
	{
		AttachCatchMeshToView(HeldFloppingFish);
	}
	// Possession can arrive after BeginPlay, so switch between hand and camera as soon as it changes
	if (bToolOnBody != ShouldShowToolOnBody())
	{
		RefreshEquippedToolVisuals();
	}
	UpdateFlashlightShare(DeltaTime);
	UpdatePush(DeltaTime);
	UpdateToolSwing(DeltaTime);
	StowTool(DeltaTime);
	UpdateRodBend(DeltaTime);
	UpdateFirstPersonArm(DeltaTime);

	// F3-10: accepted swings land when the body clip lands the blow (its ToolContact notify), not when the request arrived
	if (PendingSwingHits.Num() > 0 && GetWorld())
	{
		const double Now = GetWorld()->GetTimeSeconds();
		while (PendingSwingHits.Num() > 0 && PendingSwingHits[0] <= Now)
		{
			PendingSwingHits.RemoveAt(0);
			ResolveSwingHit();
		}
	}
}

void UCOMP_PrisonerTools::OnToolContactNotify()
{
	LastContactNotifyTime = GetWorld() ? GetWorld()->GetTimeSeconds() : -1.f;

	// G-05: the miner feels the pick bite: a small jolt of the own view when the blow meets something in reach
	ACH_Prisoner* Me = Prisoner();
	APlayerController* PC = Me ? Cast<APlayerController>(Me->GetController()) : nullptr;
	if (!IsDigSwing() || !PC || !PC->IsLocalController() || !PC->PlayerCameraManager || !Me->FirstPersonCamera || !GetWorld())
	{
		return;
	}
	const FVector Start = Me->FirstPersonCamera->GetComponentLocation();
	FHitResult Hit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(PickBite), false, Me);
	if (GetWorld()->LineTraceSingleByChannel(Hit, Start, Start + Me->GetControlRotation().Vector() * 400.f, ECC_Visibility, Params))
	{
		PC->PlayerCameraManager->StartCameraShake(URYImpactCameraShake::StaticClass(), 0.22f);
		// G-15: the pick bites into the shaft rock: a short hit-stop, like the ore and the cave
		if (Cast<AVoxelMineGrid>(Hit.GetActor()) || Cast<ATunnelMine>(Hit.GetActor()) || Cast<ADailyLabyrinthMine>(Hit.GetActor()) || Cast<ADailyCave>(Hit.GetActor()) || Cast<ACaveRubbleBlocker>(Hit.GetActor()))
		{
			URYTactileFX::HitStop(Me, 0.05f, 0.35f);
			++LocalShaftHitStops;
		}
	}
}

void UCOMP_PrisonerTools::DestroyActiveBobber()
{
	if (ActiveFishingBobber)
	{
		ActiveFishingBobber->Destroy();
		ActiveFishingBobber = nullptr;
	}
}

bool UCOMP_PrisonerTools::HasTool(int32 ToolIndex) const
{
	return ToolIndex == Basket || ToolIndex == Bag || (ToolIndex >= Pick && ToolIndex <= Lamp && (OwnedTools & (1 << ToolIndex)) != 0);
}

FText UCOMP_PrisonerTools::GetToolSource(int32 ToolIndex)
{
	switch (ToolIndex)
	{
	case Pick:
	case Lamp: return INVTEXT("Maden girisinde");
	case Axe: return INVTEXT("Odun atolyesinde");
	case Rod: return INVTEXT("Balık iskelesinde");
	default: return FText::GetEmpty();
	}
}

const TCHAR* UCOMP_PrisonerTools::GetToolName(int32 ToolIndex)
{
	static const TCHAR* Names[] = { TEXT("Kazma"), TEXT("Balta"), TEXT("Olta"), TEXT("Kafa feneri") };
	return ToolIndex >= Pick && ToolIndex <= Lamp ? Names[ToolIndex] : TEXT("");
}

const TCHAR* UCOMP_PrisonerTools::GetToolKey(int32 ToolIndex)
{
	static const TCHAR* Keys[] = { TEXT("[1]"), TEXT("[2]"), TEXT("[3]"), TEXT("[T]") };
	return ToolIndex >= Pick && ToolIndex <= Lamp ? Keys[ToolIndex] : TEXT("");
}

bool UCOMP_PrisonerTools::RequireTool(int32 ToolIndex)
{
	if (HasTool(ToolIndex))
	{
		return true;
	}
	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner()->GetController());
	if (PC && Now - LastToolHintTime > 1.5) // a held or hammered key does not fill the screen
	{
		LastToolHintTime = Now;
		PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Önce %s al: %s."), *FString(GetToolName(ToolIndex)).ToLower(), *GetToolSource(ToolIndex).ToString().ToLower())),
			ENotifySeverity::Warning);
	}
	return false;
}

void UCOMP_PrisonerTools::GiveTools(uint8 Mask)
{
	RestoreTaken(TakenTools | Mask);
}

void UCOMP_PrisonerTools::RestoreTaken(uint8 Mask)
{
	if (Prisoner()->HasAuthority())
	{
		TakenTools = Mask & AllTools;
		RefreshOwnedTools();
	}
}

void UCOMP_PrisonerTools::RefreshOwnedTools()
{
	if (!Prisoner()->HasAuthority())
	{
		return;
	}
	OwnedTools = static_cast<uint8>(TakenTools | (AllTools & ~AToolStand::OfferedIn(GetWorld())));
	if (EquippedToolSlot >= Pick + 1 && EquippedToolSlot <= Rod + 1 && !HasTool(EquippedToolSlot - 1))
	{
		EquippedToolSlot = 0;
		DestroyActiveBobber();
	}
	if (!HasTool(Lamp))
	{
		bFlashlightOn = bFlashlightSwitchOn = false;
	}
	RefreshEquippedToolVisuals();
}

void UCOMP_PrisonerTools::OnRep_OwnedTools()
{
	RefreshEquippedToolVisuals();
}

int32 UCOMP_PrisonerTools::GetToolLevel(int32 ToolIndex) const
{
	if (ToolLevels.IsValidIndex(ToolIndex))
	{
		return FMath::Clamp(ToolLevels[ToolIndex], 1, MaxToolLevel);
	}
	return 1;
}

int32 UCOMP_PrisonerTools::GetUpgradePrice(int32 CurrentLevel)
{
	const FToolUpgradeRow* Row = CurrentLevel < MaxToolLevel ? LevelRow(CurrentLevel + 1) : nullptr;
	return Row ? FMath::Max(0, Row->Price) : 0;
}

const FToolUpgradeRow* UCOMP_PrisonerTools::LevelRow(int32 Level)
{
	const UDataTable* Table = GetDefault<UCOMP_PrisonerTools>()->UpgradeTable;
	return Table && Level > 0 ? Table->FindRow<FToolUpgradeRow>(FName(*FString::Printf(TEXT("Level%d"), FMath::Min(Level, MaxToolLevel))), TEXT("ToolUpgrade"), false) : nullptr;
}

float UCOMP_PrisonerTools::GetDigWider(int32 Level)
{
	const FToolUpgradeRow* Row = LevelRow(Level);
	return Row ? FMath::Clamp(Row->DigWider, 0.f, 160.f) : 0.f;
}

float UCOMP_PrisonerTools::GetChopPower(int32 Level)
{
	const FToolUpgradeRow* Row = LevelRow(Level);
	return Row ? FMath::Clamp(Row->ChopPower, 1.f, 8.f) : 1.f;
}

int32 UCOMP_PrisonerTools::GetBasketHolds(FName ItemId, int32 Level)
{
	const FToolUpgradeRow* Row = LevelRow(Level);
	return Row ? FMath::Clamp(ItemId == FName(TEXT("Fish")) ? Row->BasketFish : Row->BasketCorn, 0, 200) : 0;
}

float UCOMP_PrisonerTools::GetReelBandMore(int32 Level)
{
	const FToolUpgradeRow* Row = LevelRow(Level);
	return Row ? FMath::Clamp(Row->ReelBandMore, 0.f, 0.3f) : 0.f;
}

float UCOMP_PrisonerTools::GetRareMore(int32 Level)
{
	const FToolUpgradeRow* Row = LevelRow(Level);
	return Row ? FMath::Clamp(Row->RareMore, 0.f, 1.f) : 0.f;
}

float UCOMP_PrisonerTools::GetReelPace(int32 Level)
{
	const FToolUpgradeRow* Row = LevelRow(Level);
	return Row ? FMath::Clamp(Row->ReelPace, 1.f, 4.f) : 1.f;
}

int32 UCOMP_PrisonerTools::GetHooks(int32 Level)
{
	const FToolUpgradeRow* Row = LevelRow(Level);
	return Row ? FMath::Clamp(Row->Hooks, 1, MostHooks) : 1;
}

int32 UCOMP_PrisonerTools::GetBagDepth(int32 Level)
{
	const FToolUpgradeRow* Row = LevelRow(Level);
	return Row ? FMath::Clamp(Row->BagDepth, 1, 50) : 1;
}

const TCHAR* UCOMP_PrisonerTools::GetNameOfLeveled(int32 ToolIndex)
{
	static const TCHAR* Names[NumLevels] = { TEXT("kazman"), TEXT("baltan"), TEXT("oltan"), TEXT("kafa fenerin"), TEXT("sepetin"), TEXT("çantan") };
	return ToolIndex >= 0 && ToolIndex < NumLevels ? Names[ToolIndex] : TEXT("");
}

UStaticMesh* UCOMP_PrisonerTools::GetBagMesh(int32 Level)
{
	const int32 At = FMath::Clamp(Level, 1, MaxToolLevel);
	return LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Art/Tools/Bag/SM_Tool_Bag_L%d.SM_Tool_Bag_L%d"), At, At));
}

UStaticMesh* UCOMP_PrisonerTools::GetHookMesh()
{
	return GetDefault<UCOMP_PrisonerTools>()->HookMesh;
}

void UCOMP_PrisonerTools::HangHooksOnRod(UInstancedStaticMeshComponent* On, int32 Level)
{
	if (!On)
	{
		return;
	}
	const int32 More = GetHooks(Level) - 1;
	On->SetStaticMesh(GetHookMesh());
	if (On->GetInstanceCount() == More)
	{
		return;
	}
	On->ClearInstances();
	// The line comes down from the tip to the lure on this side of the rod (build_tool_rod_g91.py: SIDE, line, park)
	const FVector Side(FMath::Cos(PI * 1.39), -FMath::Sin(PI * 1.39), 0.0);
	constexpr double HookSize = 1.45; // seen from the hand, a metre away
	for (int32 i = 0; i < More; ++i)
	{
		const double Z = 142.0 - i * 15.0;
		const double Out = FMath::GetMappedRangeValueClamped(FVector2D(158.8, 76.0), FVector2D(1.55, 3.2), Z) + 0.7; // on the outside, or the rod hides them from its owner
		// each turned a little further, so that they do not cover one another
		On->AddInstance(FTransform(FRotator(0.0, FMath::RadiansToDegrees(FMath::Atan2(Side.Y, Side.X)) + (i % 2 ? 38.0 : -38.0), 0.0), Side * Out + FVector(0.0, 0.0, Z), FVector(HookSize)));
	}
}

void UCOMP_PrisonerTools::RestoreLevels(const TArray<int32>& Levels, int32 BagLevel)
{
	if (Prisoner()->HasAuthority())
	{
		// G-91: a save from before was pick, hoe, rod, lamp and, since G-82, axe, basket. The hoe is gone, the rest keep their levels.
		// G-203: the fifth level of an older save is the fourth now, which is just as strong
		static const int32 Before[NumLevels] = { 0, 4, 2, 3, 5, INDEX_NONE };
		const bool bBefore = Levels.Num() == 4 || Levels.Num() == 6;
		TArray<int32> Now;
		for (int32 i = 0; i < NumLevels; ++i)
		{
			const int32 From = bBefore ? Before[i] : i;
			Now.Add(Levels.IsValidIndex(From) ? FMath::Clamp(Levels[From], 1, MaxToolLevel) : 1);
		}
		Now[Bag] = FMath::Clamp(BagLevel, 1, MaxToolLevel); // G-238
		ToolLevels = MoveTemp(Now);
		ApplyToolLevelEffects();
	}
}

bool UCOMP_PrisonerTools::CanAffordToolUpgrade(int32 ToolIndex) const
{
	const int32 Price = GetUpgradePrice(GetToolLevel(ToolIndex));
	return Price > 0 && Prisoner()->StashComponent && Prisoner()->StashComponent->PersonalBlackMarketCoins >= Price;
}

UStaticMesh* UCOMP_PrisonerTools::GetToolMesh(int32 ToolIndex, int32 Level)
{
	const UCOMP_PrisonerTools* Held = GetDefault<UCOMP_PrisonerTools>();
	if (ToolIndex == Basket)
	{
		return Held->BasketMesh;
	}
	if (ToolIndex == Bag)
	{
		return GetBagMesh(Level);
	}
	const int32 At = ToolIndex * MaxToolLevel + FMath::Clamp(Level, 1, MaxToolLevel) - 1;
	return Held->ToolMeshes.IsValidIndex(At) ? Held->ToolMeshes[At].Get() : nullptr;
}

UStaticMesh* UCOMP_PrisonerTools::GetReelMesh(int32 Level)
{
	const UCOMP_PrisonerTools* Held = GetDefault<UCOMP_PrisonerTools>();
	const int32 At = FMath::Clamp(Level, 1, MaxToolLevel) - 1;
	return Held->ReelMeshes.IsValidIndex(At) ? Held->ReelMeshes[At].Get() : nullptr;
}

void UCOMP_PrisonerTools::Server_UpgradeTool_Implementation(int32 ToolIndex)
{
	if (!Prisoner()->HasAuthority() || !ToolLevels.IsValidIndex(ToolIndex) || !Prisoner()->StashComponent)
	{
		return;
	}
	// Who: the owner, for himself. How far: the server measures his way to the bench (G-91). How often: each of the three steps costs money
	if (Prisoner()->bIsTased || !AToolBench::IsAtBench(Prisoner()) || !RequireTool(ToolIndex)) // G-150: only what he has
	{
		return;
	}
	const int32 CurLv = GetToolLevel(ToolIndex);
	if (CurLv >= MaxToolLevel)
	{
		return;
	}

	// G-77: the server's own price, out of the player's own money; no money, no step
	const int32 Price = GetUpgradePrice(CurLv);
	if (Price <= 0 || !Prisoner()->StashComponent->SpendPersonalCoins(Price))
	{
		return;
	}

	ToolLevels[ToolIndex] = FMath::Clamp(CurLv + 1, 1, MaxToolLevel);
	ApplyToolLevelEffects();
	if (ACaveOddity* Held = ToolIndex == Basket ? ACaveOddity::CarriedBy(Prisoner()) : nullptr)
	{
		Held->RaiseBasket(ToolLevels[ToolIndex]); // the one in his hands too
	}
}

void UCOMP_PrisonerTools::OnRep_ToolLevels()
{
	ApplyToolLevelEffects();
}

void UCOMP_PrisonerTools::ApplyToolLevelEffects()
{
	if (Prisoner()->FlashlightBeam)
	{
		const float Mult = GetFlashlightRangeMultiplier();
		Prisoner()->FlashlightBeam->SetIntensity(GetFlashlightBrightness(Prisoner()->IsLocallyControlled()) * FlashlightShare);
		Prisoner()->FlashlightBeam->SetAttenuationRadius(FlashlightRadius * Mult);
		Prisoner()->FlashlightBeam->SetOuterConeAngle(FlashlightCone + (GetToolLevel(Lamp) - 1) * FlashlightConePerLevel);
	}
	RefreshEquippedToolVisuals();
}

float UCOMP_PrisonerTools::GetSwingPace() const
{
	const UCOMP_PrisonerStash* Stash = Prisoner() ? Prisoner()->GetStashComponent() : nullptr;
	return Stash ? FMath::Max(0.1f, Stash->BodyPace) : 1.f;
}

void UCOMP_PrisonerTools::Multicast_PlayToolSwing_Implementation(bool bDig)
{
	LastSwingAnimTime = GetWorld() ? GetWorld()->GetTimeSeconds() : -1.f;
	bLastSwingWasDig = bDig && DigSwingAnim;
	if (bLastSwingWasDig)
	{
		Prisoner()->PlayOneShot(DigSwingAnim, DigClipRate * GetSwingPace());
	}
	else
	{
		Prisoner()->PlayOneShot(ToolSwingAnim, GetSwingPace());
	}
}

// G-150: a tool he does not own is not even asked for
void UCOMP_PrisonerTools::HandleEquipSlot1() { if (RequireTool(Pick)) { Server_EquipToolSlot(EquippedToolSlot == 1 ? 0 : 1); } }

void UCOMP_PrisonerTools::HandleEquipSlot2() { if (RequireTool(Axe)) { Server_EquipToolSlot(EquippedToolSlot == 2 ? 0 : 2); } }

void UCOMP_PrisonerTools::HandleEquipSlot3() { if (RequireTool(Rod)) { Server_EquipToolSlot(EquippedToolSlot == 3 ? 0 : 3); } }

void UCOMP_PrisonerTools::HandleEquipSlot5() { Server_EquipToolSlot(EquippedToolSlot == UCOMP_SoilVacuum::ToolSlot ? 0 : UCOMP_SoilVacuum::ToolSlot); }

void UCOMP_PrisonerTools::HandleEquipSlot6() { Server_EquipToolSlot(EquippedToolSlot == UCOMP_ChainSaw::ToolSlot ? 0 : UCOMP_ChainSaw::ToolSlot); }


void UCOMP_PrisonerTools::HandleEquipSlot8() { Server_EquipToolSlot(EquippedToolSlot == UCOMP_FishingNet::ToolSlot ? 0 : UCOMP_FishingNet::ToolSlot); }

void UCOMP_PrisonerTools::HandleHolster()    { Server_EquipToolSlot(0); }

void UCOMP_PrisonerTools::HandleToggleFlashlight()
{
	if (URYTactileComponent* Tactile = Prisoner()->GetTactileComponent(); Tactile && Tactile->LocalKey(EKeys::T))
	{
		return; // G-178: at a game table it takes the view back to the table
	}
	if (RequireTool(Lamp))
	{
		Server_ToggleFlashlight();
	}
}

void UCOMP_PrisonerTools::HandleSecondaryUse()
{
	if (URYTactileComponent* Tactile = Prisoner()->GetTactileComponent(); Tactile && !Prisoner()->bIsTased)
	{
		if (Tactile->LocalHandleInput(ERYTactileAction::AltPress))
		{
			return;
		}
	}
	if (Prisoner()->GetInteractionComponent()->HandleOddityStow())
	{
		return; // G-174: the find in his hands goes into the bag
	}
	if (!Prisoner()->bIsTased && Prisoner()->GetSports()->HandleAltPress())
	{
		return; // G-188: a pass, a bounce, a call for the ball
	}
	Prisoner()->GetSmokingComponent()->HandleAltPress(); // G-126: a ring, another brand
}

void UCOMP_PrisonerTools::HandleSecondaryUseRelease()
{
	if (URYTactileComponent* Tactile = Prisoner()->GetTactileComponent())
	{
		Tactile->LocalHandleInput(ERYTactileAction::AltRelease);
	}
	Prisoner()->GetSports()->HandleAltRelease(); // G-188
}

void UCOMP_PrisonerTools::HandlePrimaryUse()
{
	if (Prisoner()->bIsTased || Prisoner()->IsAdminSpectating())
	{
		return;
	}
	if (URYTactileComponent* Tactile = Prisoner()->GetTactileComponent(); Tactile && Tactile->LocalHandleInput(ERYTactileAction::Press))
	{
		return; // G-15: the hands work at a station
	}
	if (HeldFloppingFish != nullptr)
	{
		SlapHeldFish();
		return;
	}
	if (IsSlapLocked())
	{
		return; // G-177: one slap too many does not open the fish
	}
	if (Prisoner()->GetInteractionComponent()->HandleOddityPress())
	{
		return; // G-52: a find in the hands, or the golden toilet
	}
	if (Prisoner()->GetInteractionComponent()->HandleGymPress())
	{
		return; // G-124: a repetition, a punch, a weight in the hands
	}
	if (AClubStage::HandleClick(Prisoner()))
	{
		return; // G-100: a sip
	}
	if (ADormCanteen::HandleClick(Prisoner()))
	{
		return; // G-115: a sip
	}
	if (Prisoner()->GetSmokingComponent()->HandlePress())
	{
		return; // G-126: lights it, draws on it
	}
	if (EquippedToolSlot == 0)
	{
		Prisoner()->GetInteractionComponent()->HandleBallPress(); // G-113
		HintMissingTool(); // G-150
		return;
	}
	if (UCOMP_PowerTool* Power = Prisoner()->GetPowerTool(EquippedToolSlot))
	{
		Power->SetHeld(true); // G-83, G-84
		return;
	}
	if (EquippedToolSlot == 3)
	{
		if (ActiveFishingBobber != nullptr)
		{
			if (ActiveFishingBobber->IsReelingForDisplay() || ActiveFishingBobber->BobberState == EFishingBobberState::Biting)
			{
				ActiveFishingBobber->LocalReelInput(true); // F4-06: the caster's client reacts and reels at once
				Server_SetFishingReelHeld(true);
			}
			else
			{
				TriggerToolSwing();
				ActiveFishingBobber->LocalReelInput(true); // the server may be in the bite already: his own copy must know that he holds
				Server_ReelFishingLine();
			}
		}
		else
		{
			bChargingCast = true;
			CastChargeAlpha = 0.25f;
		}
	}
	else if (ToolSwingTimer <= 0.04f)
	{
		if (EquippedToolSlot == 1 || EquippedToolSlot == 2)
		{
			if (Prisoner()->StaminaComponent && !Prisoner()->StaminaComponent->CanSwing())
			{
				return;
			}
			// Predictive deduction on remote owning client; listen-server host deducts in Server_SwingTool_Implementation.
			if (!Prisoner()->HasAuthority() && Prisoner()->StaminaComponent)
			{
				Prisoner()->StaminaComponent->TryConsumeSwing();
			}
		}
		TriggerToolSwing();
		Server_SwingTool();
	}
}

bool UCOMP_PrisonerTools::IsSceneryRock(const AActor* Actor)
{
	return ADailyCave::IsAboveMine(Actor) && (Cast<AMineOreNode>(Actor) || Cast<ACaveWorkNode>(Actor) || Cast<ACaveCarvableWall>(Actor)
		|| Cast<ACaveDiggableGrid>(Actor) || Cast<ACaveEmbeddedFindActor>(Actor));
}

bool UCOMP_PrisonerTools::IsRock(const AActor* Actor)
{
	if (IsSceneryRock(Actor))
	{
		return false; // G-174: nobody is told to fetch a pick for it
	}
	const ACaveWorkNode* Node = Cast<ACaveWorkNode>(Actor);
	return (Node && Node->IsDiamond()) || Cast<ADailyCave>(Actor) || Cast<AVoxelMineGrid>(Actor) || Cast<ATunnelMine>(Actor) || Cast<ADailyLabyrinthMine>(Actor)
		|| Cast<ACaveCarvableWall>(Actor) || Cast<ACaveDiggableGrid>(Actor) || Cast<AMineOreNode>(Actor) || Cast<AMineShaftRockLayer>(Actor) || Cast<ACaveRubbleBlocker>(Actor);
}

void UCOMP_PrisonerTools::HintMissingTool()
{
	if ((HasTool(Pick) && HasTool(Axe) && HasTool(Rod)) || !Prisoner()->FirstPersonCamera || !GetWorld())
	{
		return;
	}
	const FVector Start = Prisoner()->FirstPersonCamera->GetComponentLocation();
	FHitResult Hit;
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(MissingTool), false, Prisoner());
	if (GetWorld()->LineTraceSingleByChannel(Hit, Start, Start + Prisoner()->GetControlRotation().Vector() * 400.f, ECC_Visibility, Params))
	{
		if (Cast<AChoppableTree>(Hit.GetActor()))
		{
			RequireTool(Axe);
		}
		else if (IsRock(Hit.GetActor()) || (Cast<ACaveEmbeddedFindActor>(Hit.GetActor()) && !IsSceneryRock(Hit.GetActor())))
		{
			RequireTool(Pick);
		}
	}
	else if (AToolStand::IsNearStandOf(Prisoner(), Rod))
	{
		RequireTool(Rod); // he clicks at the water
	}
}

void UCOMP_PrisonerTools::HandlePrimaryUseRelease()
{
	Prisoner()->GetInteractionComponent()->HandleOddityRelease(); // G-52
	Prisoner()->GetInteractionComponent()->HandleBallRelease(); // G-113
	Prisoner()->GetSmokingComponent()->HandleRelease(); // G-126
	Prisoner()->GetInteractionComponent()->HandleGymRelease(); // G-124
	if (UCOMP_PowerTool* Power = Prisoner()->GetPowerTool(EquippedToolSlot))
	{
		Power->SetHeld(false);
	}
	if (URYTactileComponent* Tactile = Prisoner()->GetTactileComponent(); Tactile && Tactile->LocalHandleInput(ERYTactileAction::Release))
	{
		return;
	}
	if (ActiveFishingBobber != nullptr)
	{
		ActiveFishingBobber->LocalReelInput(false);
		Server_SetFishingReelHeld(false);
	}
	if (bChargingCast)
	{
		bChargingCast = false;
		const float Power = FMath::Clamp(CastChargeAlpha, 0.25f, 1.f);
		CastChargeAlpha = 0.f;
		if (EquippedToolSlot == 3 && ActiveFishingBobber == nullptr)
		{
			TriggerToolSwing();
			Server_CastFishingLine(Power);
		}
	}
}

void UCOMP_PrisonerTools::Server_CastFishingLine_Implementation(float ChargeAlpha)
{
	// Who: the owner. How often: one cast per 0.4 s. Not with a fish in the hand or while working a station by hand.
	const URYTactileComponent* Tactile = Prisoner()->GetTactileComponent();
	if (EquippedToolSlot != 3 || !HasTool(Rod) || ActiveFishingBobber != nullptr || !GetWorld() || Prisoner()->bIsTased || !FMath::IsFinite(ChargeAlpha)
		|| HeldFloppingFish != nullptr || (Tactile && Tactile->GetActiveStation() != nullptr)
		|| (LastCastTime >= 0.0 && GetWorld()->GetTimeSeconds() - LastCastTime < 0.4))
	{
		return;
	}
	if (!AGM_PrisonIsland::IsNearFishingPier(GetWorld(), Prisoner()->GetActorLocation()))
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner()->GetController()))
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Balık yalnızca balıkçı iskelesinin çevresinde tutulur!")), ENotifySeverity::Warning);
		}
		return;
	}
	LastCastTime = GetWorld()->GetTimeSeconds();
	Multicast_PlayToolSwing(false);

	const FVector SpawnLoc = GetFishingRodTipWorldLocation();
	const FVector AimDir = Prisoner()->GetControlRotation().Vector();
	const float Speed = FMath::Lerp(680.f, 1480.f, FMath::Clamp(ChargeAlpha, 0.f, 1.f));
	const FVector LaunchVel = AimDir * Speed + FVector(0.f, 0.f, 320.f);

	FActorSpawnParameters Params;
	Params.Owner = Prisoner();
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	if (AFishingBobber* Bobber = GetWorld()->SpawnActor<AFishingBobber>(AFishingBobber::StaticClass(), SpawnLoc, FRotator::ZeroRotator, Params))
	{
		ActiveFishingBobber = Bobber;
		Bobber->LaunchFromCaster(Prisoner(), LaunchVel);
		// F5-06: a cast counts as fishing here for the co-op check (server)
		if (URYWorkCoopSubsystem* Coop = URYWorkCoopSubsystem::Get(this))
		{
			Coop->NoteWork(Prisoner()->GetController(), EWorkJobType::Fishing, Prisoner()->GetActorLocation());
		}
	}
}

void UCOMP_PrisonerTools::Server_ReelFishingLine_Implementation()
{
	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	if (Prisoner()->bIsTased || EquippedToolSlot != 3 || (LastReelTapTime >= 0.0 && Now - LastReelTapTime < 0.15))
	{
		return;
	}
	LastReelTapTime = Now;
	if (IsValid(ActiveFishingBobber))
	{
		ActiveFishingBobber->HandleReelInput();
	}
}

void UCOMP_PrisonerTools::Server_SetFishingReelHeld_Implementation(bool bHeld)
{
	// How often: a budget of 20 changes a second (burst 8); letting go always counts, so the reel never sticks held
	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	ReelHeldBudget = FMath::Min(8.f, ReelHeldBudget + static_cast<float>(Now - LastReelHeldTime) * 20.f);
	LastReelHeldTime = Now;
	if (bHeld && (Prisoner()->bIsTased || EquippedToolSlot != 3 || ReelHeldBudget < 1.f))
	{
		return;
	}
	ReelHeldBudget = FMath::Max(0.f, ReelHeldBudget - 1.f);
	if (IsValid(ActiveFishingBobber))
	{
		ActiveFishingBobber->SetReelHeld(bHeld);
	}
}

void UCOMP_PrisonerTools::SlapHeldFish()
{
	if (IsValid(HeldFloppingFish) && !Prisoner()->bIsTased && HeldFloppingFish->WantSlap())
	{
		Server_SlapHeldFish();
	}
}

void UCOMP_PrisonerTools::Server_SlapHeldFish_Implementation()
{
	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	if (Prisoner()->bIsTased || (LastSlapTime >= 0.0 && Now - LastSlapTime < 0.3))
	{
		return;
	}
	LastSlapTime = Now;
	if (IsValid(HeldFloppingFish))
	{
		HeldFloppingFish->ApplySlapFromHolder(Prisoner());
	}
}

void UCOMP_PrisonerTools::PickupFloppingFish(ACaughtSeaActor* Fish)
{
	if (!Prisoner()->HasAuthority() || !Fish)
	{
		return;
	}
	HeldFloppingFish = Fish;
	AttachCatchMeshToView(Fish);
	RefreshEquippedToolVisuals();
}

USceneComponent* UCOMP_PrisonerTools::GetCatchParent() const
{
	return ShouldShowToolOnBody() ? static_cast<USceneComponent*>(Prisoner()->GetMesh()) : Prisoner()->FirstPersonCamera.Get();
}

void UCOMP_PrisonerTools::AttachCatchMeshToView(ACaughtSeaActor* Fish)
{
	if (!Fish || !Prisoner()->FirstPersonCamera)
	{
		return;
	}
	if (ShouldShowToolOnBody())
	{
		Fish->AttachToComponent(Prisoner()->GetMesh(), FAttachmentTransformRules::SnapToTargetNotIncludingScale); // G-61: the fish itself goes between both hands
		Fish->ShowInHands();
		return;
	}
	Fish->AttachToComponent(Prisoner()->FirstPersonCamera, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
	Fish->ShowInHands(); // G-235: at once where it stays
}

bool UCOMP_PrisonerTools::IsSlapLocked() const
{
	const UWorld* World = GetWorld();
	return World && FishGoneTime >= 0.0 && World->GetTimeSeconds() - FishGoneTime < AfterSlapSeconds;
}

void UCOMP_PrisonerTools::ClearHeldFloppingFish(ACaughtSeaActor* Fish)
{
	if (HeldFloppingFish == Fish)
	{
		HeldFloppingFish = nullptr;
		FishGoneTime = GetWorld() ? GetWorld()->GetTimeSeconds() : -1.0;
		RefreshEquippedToolVisuals();
	}
}

void UCOMP_PrisonerTools::OnRep_HeldFloppingFish()
{
	if (HeldFloppingFish)
	{
		AttachCatchMeshToView(HeldFloppingFish);
	}
	else
	{
		FishGoneTime = GetWorld() ? GetWorld()->GetTimeSeconds() : -1.0; // G-177: on his own machine from the moment he sees it
	}
	RefreshEquippedToolVisuals();
}

FVector UCOMP_PrisonerTools::GetFishingRodTipWorldLocation() const
{
	if (Prisoner()->EquippedToolMesh && Prisoner()->EquippedToolMesh->IsVisible())
	{
		// the middle of the tip ring, at every level; G-158: where the bend takes it
		return Prisoner()->EquippedToolMesh->GetComponentTransform().TransformPosition(BentRod && BentRod->IsBent() ? BentRod->GetTip() : FVector(0.f, 0.f, 160.f));
	}
	if (Prisoner()->FirstPersonCamera)
	{
		return Prisoner()->FirstPersonCamera->GetComponentLocation() + Prisoner()->GetControlRotation().Vector() * 75.f + FVector(0.f, 0.f, 10.f);
	}
	return Prisoner()->GetActorLocation() + Prisoner()->GetActorForwardVector() * 75.f + FVector(0.f, 0.f, 60.f);
}

void UCOMP_PrisonerTools::ClearActiveBobber(AFishingBobber* Bobber)
{
	if (ActiveFishingBobber == Bobber)
	{
		ActiveFishingBobber = nullptr;
	}
}

void UCOMP_PrisonerTools::Server_SwingTool_Implementation()
{
	if ((EquippedToolSlot != 1 && EquippedToolSlot != 2) || !HasTool(EquippedToolSlot - 1) || !Prisoner()->FirstPersonCamera || !GetWorld() || Prisoner()->bIsTased)
	{
		return;
	}

	const double Now = GetWorld()->GetTimeSeconds();
	if ((Now - LastServerSwingTime) < static_cast<double>(ServerSwingCooldown / GetSwingPace()))
	{
		return;
	}
	if (Prisoner()->StaminaComponent && !Prisoner()->StaminaComponent->TryConsumeSwing())
	{
		return;
	}
	LastServerSwingTime = Now;

	Multicast_PlayToolSwing(IsDigSwing());
	PendingSwingHits.Add(Now + SwingContactTime / GetSwingPace());
}

void UCOMP_PrisonerTools::ResolveSwingHit()
{
	// The tool may have been put away or the prisoner knocked down while the blow was coming
	if ((EquippedToolSlot != 1 && EquippedToolSlot != 2) || !Prisoner()->FirstPersonCamera || !GetWorld() || Prisoner()->bIsTased)
	{
		return;
	}

	const FVector Start = Prisoner()->FirstPersonCamera->GetComponentLocation();
	const FVector Dir = Prisoner()->GetControlRotation().Vector();
	const FVector End = Start + (Dir * 400.f);

	FHitResult Hit;
	FCollisionQueryParams Params;
	Params.AddIgnoredActor(Prisoner());

	// Check Pawn sweep first so hitting Guards works reliably (ACharacter capsules ignore ECC_Visibility by default!)
	FHitResult PawnHit;
	FCollisionObjectQueryParams PawnObjParams;
	PawnObjParams.AddObjectTypesToQuery(ECC_Pawn);
	if (GetWorld()->SweepSingleByObjectType(PawnHit, Start, End, FQuat::Identity, PawnObjParams, FCollisionShape::MakeSphere(32.f), Params))
	{
		if (AAI_GuardPatrol* Guard = Cast<AAI_GuardPatrol>(PawnHit.GetActor()))
		{
			Guard->ProvokeByPrisoner(Prisoner());
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner()->GetController()))
			{
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("Gardiyana vurdun! SİNİRLENDİ, KAÇ!!")), ENotifySeverity::Danger);
			}
			return;
		}
		if (AMineCreature* Creature = Cast<AMineCreature>(PawnHit.GetActor()); Creature && !Creature->IsDead()) // G-41
		{
			Creature->TakeToolHit(Prisoner(), PawnHit.ImpactPoint);
			return;
		}
	}

	ACaveOddity::IgnoreLoot(GetWorld(), Params); // G-75: stone on the floor does not stop the pick
	if (GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params))
	{
		AActor* HitActor = Hit.GetActor();

		if (AAI_GuardPatrol* Guard = Cast<AAI_GuardPatrol>(HitActor))
		{
			Guard->ProvokeByPrisoner(Prisoner());
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner()->GetController()))
			{
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("Gardiyana vurdun! SİNİRLENDİ, KAÇ!!")), ENotifySeverity::Danger);
			}
			return;
		}

		// G-91: the pick is for rock, the axe for wood
		const bool bPick = EquippedToolSlot == Pick + 1;
		auto Say = [this](const TCHAR* Text)
		{
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner()->GetController()))
			{
				PC->Client_ShowStatusMessage(FText::FromString(Text), ENotifySeverity::Warning);
			}
		};
		// G-150: he may not have the other one yet
		auto WrongTool = [this, &Say](int32 Needed, const TCHAR* Text)
		{
			if (RequireTool(Needed))
			{
				Say(Text);
			}
		};
		ACaveWorkNode* Diamond = Cast<ACaveWorkNode>(HitActor);
		if (Diamond && !Diamond->IsDiamond())
		{
			Diamond = nullptr;
		}
		if (AChoppableTree* Tree = Cast<AChoppableTree>(HitActor))
		{
			if (bPick)
			{
				WrongTool(Axe, TEXT("Kazma ağaç kesmez! [2] BALTA kullan."));
			}
			else
			{
				Tree->ApplyAxeHit(Prisoner(), Hit.ImpactPoint, Dir);
			}
		}
		else if (IsSceneryRock(HitActor)) // G-174: only the mine below is dug
		{
			if (bPick)
			{
				Say(TEXT("Buradaki kaya kırılmaz. Maden aşağıda."));
			}
		}
		else if (ACaveEmbeddedFindActor* EmbeddedFind = Cast<ACaveEmbeddedFindActor>(HitActor))
		{
			EmbeddedFind->Interact_Implementation(Prisoner()->GetController());
		}
		else if (!bPick)
		{
			if (IsRock(HitActor))
			{
				WrongTool(Pick, TEXT("Balta kaya kırmaz! [1] KAZMA kullan."));
			}
		}
		else if (AVoxelMineGrid* MineGrid = Cast<AVoxelMineGrid>(HitActor))
		{
			MineGrid->HandlePickaxeHit(Prisoner(), Hit.GetComponent(), Hit.Item, Hit.ImpactPoint);
		}
		else if (ATunnelMine* Tunnels = Cast<ATunnelMine>(HitActor)) // G-41
		{
			Tunnels->HandlePickaxeHit(Prisoner(), Hit.ImpactPoint);
		}
		else if (ADailyCave* DailyCave = Cast<ADailyCave>(HitActor)) // G-43
		{
			DailyCave->HandlePickaxeHit(Prisoner(), Hit.GetComponent(), Hit.Item, Hit.ImpactPoint);
		}
		else if (ADailyLabyrinthMine* LabMine = Cast<ADailyLabyrinthMine>(HitActor)) // G-42
		{
			LabMine->HandlePickaxeHit(Prisoner(), Hit.GetComponent(), Hit.ImpactPoint);
		}
		else if (ACaveCarvableWall* CarveWall = Cast<ACaveCarvableWall>(HitActor))
		{
			CarveWall->HandlePickaxeCarve(Prisoner()->GetController(), Hit.ImpactPoint, Hit.ImpactNormal);
		}
		else if (ACaveDiggableGrid* DigGrid = Cast<ACaveDiggableGrid>(HitActor))
		{
			DigGrid->HandlePickaxeHit(Prisoner()->GetController(), Hit.ImpactPoint, Hit.ImpactNormal);
		}
		else if (Diamond)
		{
			Diamond->ApplyPickaxeHit(Prisoner(), Hit.ImpactPoint); // G-25: a find in the wall or a vein takes plain pickaxe blows
		}
		else if (AMineOreNode* OreNode = Cast<AMineOreNode>(HitActor))
		{
			OreNode->ApplyPickaxeHit(Prisoner(), Hit.ImpactPoint);
		}
		else if (ACaveRubbleBlocker* Rubble = Cast<ACaveRubbleBlocker>(HitActor)) // G-268
		{
			Rubble->HandlePickaxeHit(Prisoner(), Hit.GetComponent(), Hit.Item, Hit.ImpactPoint);
		}
		else if (AMineShaftRockLayer* RockLayer = Cast<AMineShaftRockLayer>(HitActor))
		{
			RockLayer->ApplyPickaxeHit(Prisoner(), Hit.ImpactPoint);
		}
	}
}

void UCOMP_PrisonerTools::Server_EquipToolSlot_Implementation(int32 NewSlot)
{
	if (Prisoner()->bIsTased)
	{
		return;
	}
	if (NewSlot == Lamp + 1)
	{
		return; // G-111: the headlamp is worn, not held; only Server_ToggleFlashlight switches it
	}
	if (NewSlot != 0 && Cast<ACaveHopper>(Prisoner()->GetCarriedActor()))
	{
		return; // G-45: both hands hold the hopper
	}
	if (NewSlot != 0 && (ACaveOddity::CarriedBy(Prisoner()) || ACaveOddity::HelpedBy(Prisoner()) || ACaveOddity::SatOn(Prisoner())))
	{
		return; // G-52: so does a find; and nobody chops wood on the toilet
	}
	if (NewSlot != 0 && (ARocketChair::CarriedBy(Prisoner()) || ARocketCargo::CarriedBy(Prisoner()) || ARocketChair::SatOn(Prisoner())))
	{
		return; // G-53
	}
	if (NewSlot != 0 && ATuktuk::RiddenBy(Prisoner()))
	{
		return; // G-79
	}
	if (NewSlot != 0 && ADormFixture::SatOn(Prisoner()))
	{
		return; // G-47: no tools in bed
	}
	if (NewSlot != 0 && AClubStage::SatOn(Prisoner()))
	{
		return; // G-100: nor on the club ship's sofas
	}
	if (NewSlot != 0 && AGymStation::SatOn(Prisoner()))
	{
		return; // G-124: both hands are on the bar
	}
	if (const UCOMP_PowerTool* Power = Prisoner()->GetPowerTool(NewSlot))
	{
		if (!Power->IsOwned())
		{
			return; // G-83, G-84, G-87: not bought
		}
		EquippedToolSlot = NewSlot;
	}
	else if (NewSlot > 3)
	{
		return; // no such tool
	}
	else
	{
		if (NewSlot > 0 && !RequireTool(NewSlot - 1))
		{
			return; // G-150: not taken yet
		}
		EquippedToolSlot = FMath::Clamp(NewSlot, 0, 3);
	}
	if (EquippedToolSlot != 3 && ActiveFishingBobber)
	{
		ActiveFishingBobber->Destroy();
		ActiveFishingBobber = nullptr;
	}
	RefreshEquippedToolVisuals();
}

void UCOMP_PrisonerTools::Server_ToggleFlashlight_Implementation()
{
	// Hands-free headlamp: works with any tool in hand or empty hands, one press per cooldown, none while tased.
	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	if (Prisoner()->bIsTased || (LastFlashlightToggleTime >= 0.0 && Now - LastFlashlightToggleTime < FlashlightToggleCooldown))
	{
		return;
	}
	LastFlashlightToggleTime = Now;
	if (!RequireTool(Lamp))
	{
		return; // G-150
	}
	if (IsLampKeptDark())
	{
		// G-168: the switch is not touched: he gets up with the lamp as he sat down
		APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner()->GetController());
		if (PC && Now - LastToolHintTime > 1.5)
		{
			LastToolHintTime = Now;
			PC->Client_ShowStatusMessage(INVTEXT("Oyun sürerken kafa feneri kapalı kalır."), ENotifySeverity::Info);
		}
		return;
	}
	bFlashlightSwitchOn = !bFlashlightSwitchOn;
	ServerRefreshLamp();
}

// G-168: one place decides whether the lamp burns, so no way out of a game can leave it wrong
bool UCOMP_PrisonerTools::IsLampKeptDark() const
{
	const URYTactileComponent* Tactile = Prisoner()->GetTactileComponent();
	const AActor* At = Tactile ? Tactile->GetActiveStation() : nullptr;
	const IRYTactileStation* Station = IsValid(At) ? Cast<IRYTactileStation>(At) : nullptr;
	return (Station && Station->TactileDarkensLamp()) || (GetWorld() && GetWorld()->GetTimeSeconds() < LampDarkUntil);
}

void UCOMP_PrisonerTools::ServerRefreshLamp()
{
	const ACH_Prisoner* Me = Prisoner();
	if (!Me || !Me->HasAuthority() || Me->IsActorBeingDestroyed())
	{
		return;
	}
	const bool bLit = bFlashlightSwitchOn && HasTool(Lamp) && !IsLampKeptDark();
	if (bLit != bFlashlightOn)
	{
		bFlashlightOn = bLit; // everybody sees it: replicated
		RefreshEquippedToolVisuals(); // the host gets no OnRep
	}
}

void UCOMP_PrisonerTools::ServerDarkenLampFor(float Seconds)
{
	LampDarkUntil = GetWorld() ? GetWorld()->GetTimeSeconds() + Seconds : 0.0;
	ServerRefreshLamp();
}

void UCOMP_PrisonerTools::OnRep_EquippedTool()
{
	RefreshEquippedToolVisuals();
}

void UCOMP_PrisonerTools::OnRep_FlashlightOn()
{
	RefreshEquippedToolVisuals();
}

bool UCOMP_PrisonerTools::ShouldShowToolOnBody() const
{
	return Prisoner()->bIsThirdPerson || !Prisoner()->IsLocallyControlled();
}

void UCOMP_PrisonerTools::UpdateFirstPersonHands(float DeltaSeconds, bool bHoldsTool)
{
	URYFirstPersonHands* Hands = Prisoner()->FirstPersonHands;
	if (!bHoldsTool)
	{
		FRYSeatGrips Seat; // G-102
		const bool bSeat = !bToolOnBody && FRYSeatGrips::Find(Prisoner(), Seat);
		const bool bShown = !bToolOnBody && !ASeatedGameTable::SatOn(Prisoner()); // G-142: at a game table only the cards and the tiles are in the view
		Hands->UpdateHands(DeltaSeconds, bShown, nullptr, bPushHands ? &PushGrip : nullptr, bSeat ? &Seat : nullptr);
		return;
	}
	const FHeldToolSetup& Setup = HeldToolSetups[EquippedToolSlot - 1];
	const FTransform ToolRel = Prisoner()->EquippedToolMesh->GetRelativeTransform();
	FRYToolHold Hold;
	Hold.Grip = ToolRel.TransformPosition(Setup.Grip);
	Hold.Shaft = ToolRel.GetUnitAxis(EAxis::Z);
	Hold.Elbow = Setup.ViewElbow;
	Hold.OtherElbow = Setup.OtherElbow;
	Hold.Roll = Setup.Roll;
	Hold.OtherRoll = Setup.OtherRoll;
	Hold.Fingers = Hold.OtherFingers = Setup.Thick > 0.f ? FRYHandRig::RoundHandle(Setup.Thick) : FRYFingers(ERYHandPose::Stock);
	Hold.HandScale = Setup.ViewScale / Setup.BodyScale;
	Hold.OtherGrip = ToolRel.TransformPosition(Setup.OtherGrip);
	Hold.OtherAxis = Prisoner()->GetPowerTool(EquippedToolSlot) ? ToolRel.GetUnitAxis(EAxis::Y) : Hold.Shaft; // G-83, G-84: the second handle lies across
	if (EquippedToolSlot == 3 && Prisoner()->ToolReelMesh)
	{
		Hold.OtherFingers = ERYHandPose::Knob;
		Hold.OtherGrip = (Prisoner()->ToolReelMesh->GetRelativeTransform() * ToolRel).TransformPosition(ReelKnob);
		Hold.OtherAxis = -ToolRel.GetUnitAxis(EAxis::X); // the knob sticks out towards the player
	}
	if (EquippedToolSlot == UCOMP_FishingNet::ToolSlot)
	{
		// G-87: the folded net hangs from the right hand; on the rope the left one holds on further out, towards the net
		const AFishingNet* Out = Prisoner()->GetFishingNet()->GetNet();
		Hold.bOneHand = !IsValid(Out);
		if (IsValid(Out) && Prisoner()->FirstPersonCamera)
		{
			const FTransform Eyes = Prisoner()->FirstPersonCamera->GetComponentTransform();
			const FVector From = ToolRel.TransformPosition(UCOMP_FishingNet::RopeEnd);
			const FVector Way = (Eyes.InverseTransformPosition(Out->GetActorLocation()) - From).GetSafeNormal();
			Hold.OtherGrip = From + (Way + FVector(0.0, -0.25, 0.0)).GetSafeNormal() * 9.0;
			Hold.OtherAxis = Way;
		}
	}
	Hands->UpdateHands(DeltaSeconds, true, &Hold);
}

void UCOMP_PrisonerTools::UpdateFirstPersonArm(float DeltaSeconds)
{
	if (!Prisoner()->FirstPersonArmMesh || !Prisoner()->EquippedToolMesh)
	{
		return;
	}
	const int32 ToolIdx = EquippedToolSlot - 1;
	const bool bHoldsTool = !bToolOnBody && !bPushHands && ToolIdx >= 0 && ToolIdx < NumHeldTools && Prisoner()->EquippedToolMesh->IsVisible();
	const bool bLivingHands = Prisoner()->FirstPersonHands && Prisoner()->FirstPersonHands->IsUsable();
	if (bLivingHands)
	{
		UpdateFirstPersonHands(DeltaSeconds, bHoldsTool); // G-55
	}
	const bool bShowArm = bHoldsTool && !bLivingHands;
	Prisoner()->FirstPersonArmMesh->SetVisibility(bShowArm);
	if (!bShowArm)
	{
		return;
	}

	Prisoner()->FirstPersonArmMesh->SetStaticMesh(EquippedToolSlot == 4 ? FirstPersonArm_Flashlight : FirstPersonArm_Shaft);

	// Follow the tool's swing and reel motion: fist on the handle, forearm toward the elbow
	const FHeldToolSetup& Setup = HeldToolSetups[ToolIdx];
	const FTransform ToolRel = Prisoner()->EquippedToolMesh->GetRelativeTransform();
	const FVector Grip = ToolRel.TransformPosition(Setup.Grip);
	const FVector Shaft = ToolRel.GetUnitAxis(EAxis::Z);
	// The fist follows the handle; when a swing turns the handle toward the elbow that frame degenerates and would
	// fold the sleeve into the camera, so then the forearm direction takes over
	const FVector ToGrip = (Grip - Setup.ViewElbow).GetSafeNormal();
	const FQuat FistOnHandle = FRotationMatrix::MakeFromZX(Shaft, ToGrip).ToQuat();
	const FQuat ForearmLed = FRotationMatrix::MakeFromXZ(ToGrip, Shaft).ToQuat();
	const float Degenerate = FMath::SmoothStep(0.55f, 0.9f, static_cast<float>(FMath::Abs(FVector::DotProduct(Shaft, ToGrip))));
	Prisoner()->FirstPersonArmMesh->SetRelativeTransform(FTransform(
		FQuat::Slerp(FistOnHandle, ForearmLed, Degenerate), Grip, FVector(Setup.ViewScale / Setup.BodyScale)));
}

FTransform UCOMP_PrisonerTools::ToolInBodyHand(int32 ToolIdx) const
{
	const FHeldToolSetup& Setup = HeldToolSetups[ToolIdx];
	const FTransform ToolInGrip(FQuat::Identity, -Setup.Grip * Setup.BodyScale, FVector(Setup.BodyScale));
	return ToolInGrip * BodyHandGrip(Prisoner());
}

FTransform UCOMP_PrisonerTools::GetToolInBodyHand() const
{
	return ToolInBodyHand(FMath::Clamp(EquippedToolSlot - 1, 0, NumHeldTools - 1));
}

UStaticMeshComponent* UCOMP_PrisonerTools::GetViewToolOnBody(FTransform& OutRelative, FName& OutBone) const
{
	const int32 ToolIdx = EquippedToolSlot - 1;
	if (bToolOnBody || ToolIdx < 0 || ToolIdx >= NumHeldTools || !Prisoner()->EquippedToolMesh || !Prisoner()->EquippedToolMesh->IsVisible())
	{
		return nullptr;
	}
	OutRelative = ToolInBodyHand(ToolIdx);
	OutBone = RightHandBone;
	return Prisoner()->EquippedToolMesh;
}

void UCOMP_PrisonerTools::RefreshEquippedToolVisuals()
{
	bToolOnBody = ShouldShowToolOnBody();
	if (Prisoner()->EquippedToolMesh)
	{
		// Both hands are busy while holding a flopping fish (or a station's prop, G-15), so hide the tool completely
		const URYTactileComponent* Tactile = Prisoner()->GetTactileComponent();
		if (HeldFloppingFish != nullptr || (Tactile && Tactile->IsHoldingProp()) || bToolAway) // G-73: or lean on a cart
		{
			Prisoner()->EquippedToolMesh->SetVisibility(false);
			if (Prisoner()->ToolReelMesh)
			{
				Prisoner()->ToolReelMesh->SetVisibility(false);
			}
			Prisoner()->ToolHooksMesh->SetVisibility(false);
		}
		else if (Prisoner()->FirstPersonCamera)
		{
			const int32 ToolIdx = EquippedToolSlot - 1;
			UStaticMesh* TargetMesh = nullptr;
			switch (EquippedToolSlot)
			{
			case Pick + 1:
			case Axe + 1:
				TargetMesh = GetToolMesh(ToolIdx, GetToolLevel(ToolIdx));
				BaseToolRelRot = FRotator(14.f, -14.f, -8.f);
				break;
			case Rod + 1:
				TargetMesh = GetToolMesh(Rod, GetToolLevel(Rod));
				BaseToolRelRot = FRotator(-20.f, 0.f, -4.f);
				break;
			case UCOMP_SoilVacuum::ToolSlot:
				TargetMesh = Prisoner()->GetSoilVacuum()->GetBodyMesh();
				BaseToolRelRot = FRotator(3.f, -9.f, -3.f);
				break;
			case UCOMP_ChainSaw::ToolSlot:
				TargetMesh = Prisoner()->GetChainSaw()->GetBodyMesh();
				BaseToolRelRot = FRotator(28.f, -20.f, -12.f); // the bar up, where he sees it
				break;
			case UCOMP_FishingNet::ToolSlot:
				TargetMesh = Prisoner()->GetFishingNet()->GetBodyMesh();
				BaseToolRelRot = UCOMP_FishingNet::RestingPose();
				break;
			default:
				TargetMesh = nullptr;
				break;
			}
			const bool bWasThere = ShownSlot == EquippedToolSlot && Prisoner()->EquippedToolMesh->GetVisibleFlag();
			ShownSlot = TargetMesh && !bToolOnBody ? EquippedToolSlot : 0;
			Prisoner()->EquippedToolMesh->SetStaticMesh(TargetMesh);
			Prisoner()->EquippedToolMesh->SetVisibility(TargetMesh != nullptr);
			Prisoner()->GetSoilVacuum()->OnEquipChanged();
			Prisoner()->GetChainSaw()->OnEquipChanged();
			Prisoner()->GetFishingNet()->OnEquipChanged();

			if (TargetMesh)
			{
				const FHeldToolSetup& Setup = HeldToolSetups[ToolIdx];
				if (bToolOnBody)
				{
					Prisoner()->EquippedToolMesh->AttachToComponent(Prisoner()->GetMesh(), FAttachmentTransformRules::SnapToTargetNotIncludingScale, RightHandBone);
					Prisoner()->EquippedToolMesh->SetRelativeTransform(ToolInBodyHand(ToolIdx));
				}
				else
				{
					Prisoner()->EquippedToolMesh->AttachToComponent(Prisoner()->FirstPersonCamera, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
					BaseToolRelLoc = ViewToolLocation(ToolIdx, BaseToolRelRot);
					Prisoner()->EquippedToolMesh->SetRelativeTransform(FTransform(BaseToolRelRot, BaseToolRelLoc, FVector(Setup.ViewScale)));
					if (!bWasThere)
					{
						// G-167: hands and tool come up into the view together, like the way home of a blow
						bDrawsTool = true;
						BlowTime = SwingContactTime;
						BlowSlot = EquippedToolSlot;
						Prisoner()->EquippedToolMesh->SetRelativeLocationAndRotation(BaseToolRelLoc + DrawBlow.HitLoc, BaseToolRelRot + DrawBlow.HitTurn);
					}
				}
				Prisoner()->EquippedToolMesh->SetCastShadow(bToolOnBody);
			}

			if (Prisoner()->ToolReelMesh)
			{
				const bool bShowReel = EquippedToolSlot == Rod + 1 && TargetMesh;
				if (bShowReel)
				{
					Prisoner()->ToolReelMesh->SetStaticMesh(GetReelMesh(GetToolLevel(Rod)));
					Prisoner()->ToolReelMesh->SetRelativeLocation(ReelPlace);
					Prisoner()->ToolReelMesh->SetRelativeRotation(FRotator(0.f, 0.f, ReelSpinAngle));
				}
				Prisoner()->ToolReelMesh->SetVisibility(bShowReel);
				if (bShowReel)
				{
					HangHooksOnRod(Prisoner()->ToolHooksMesh, GetToolLevel(Rod));
				}
				Prisoner()->ToolHooksMesh->SetVisibility(bShowReel && !ActiveFishingBobber);
			}
		}
	}
	if (UStaticMeshComponent* Worn = Prisoner()->HeadlampMesh)
	{
		Worn->SetVisibility(HasTool(Lamp)); // G-150
		Worn->SetStaticMesh(GetToolMesh(Lamp, GetToolLevel(Lamp)));
		Worn->SetCustomPrimitiveDataFloat(0, bFlashlightOn ? 0.f : 1.f); // G-91: M_Tool_Lens, 1 = dark
	}
	if (Prisoner()->FlashlightBeam)
	{
		Prisoner()->FlashlightBeam->SetVisibility(bFlashlightOn);
		// Hands-free headlamp: beam always shines straight from the forehead/camera direction
		USceneComponent* BeamParent = Prisoner()->FirstPersonCamera.Get();
		if (BeamParent && Prisoner()->FlashlightBeam->GetAttachParent() != BeamParent)
		{
			Prisoner()->FlashlightBeam->AttachToComponent(BeamParent, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
			Prisoner()->FlashlightBeam->SetAbsolute(false, false, true);
			Prisoner()->FlashlightBeam->SetWorldScale3D(FVector::OneVector);
		}
		Prisoner()->FlashlightBeam->SetRelativeLocationAndRotation(FVector(20.f, 0.f, 10.f), FRotator::ZeroRotator);
		const bool bOwnBeam = Prisoner()->IsLocallyControlled();
		// F7-11: the beam you hold stays at full strength; everyone else's is dimmer on your screen (looks only, guards
		// react to bFlashlightOn). Checked here because whether the pawn is ours is known only once it is possessed.
		const float Brightness = GetFlashlightBrightness(bOwnBeam) * FlashlightShare;
		if (!FMath::IsNearlyEqual(Prisoner()->FlashlightBeam->Intensity, Brightness))
		{
			Prisoner()->FlashlightBeam->SetIntensity(Brightness);
		}
	}
}

void UCOMP_PrisonerTools::UpdateFlashlightShare(float DeltaSeconds)
{
	const UWorld* World = GetWorld();
	USpotLightComponent* Beam = Prisoner() ? Prisoner()->FlashlightBeam.Get() : nullptr;
	if (!World || !World->IsGameWorld() || !Beam || !bFlashlightOn || World->GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	const double Now = World->GetTimeSeconds();
	if (Now >= NextFlashlightLook)
	{
		NextFlashlightLook = Now + 0.1;
		// The middle of the beam and four places round it, so that a thin post does not count as a wall
		static const FVector2D Rays[] = { FVector2D(0.0, 0.0), FVector2D(0.27, 0.0), FVector2D(-0.27, 0.0), FVector2D(0.0, 0.27), FVector2D(0.0, -0.27) };
		const FTransform& At = Beam->GetComponentTransform();
		FCollisionQueryParams Params(SCENE_QUERY_STAT(HeadlampShare), false, Prisoner());
		float Sum = 0.f;
		for (const FVector2D& Ray : Rays)
		{
			const FVector To = At.GetLocation() + At.TransformVectorNoScale(FVector(1.0, Ray.X, Ray.Y).GetSafeNormal()) * FlashlightFullFrom;
			FHitResult Hit;
			const bool bHit = World->LineTraceSingleByChannel(Hit, At.GetLocation(), To, ECC_Visibility, Params);
			Sum += GetFlashlightShare(bHit ? Hit.Distance : FlashlightFullFrom);
		}
		FlashlightShareWanted = Sum / UE_ARRAY_COUNT(Rays);
	}
	FlashlightShare = FMath::FInterpTo(FlashlightShare, FlashlightShareWanted, DeltaSeconds, 5.f);
	const float Brightness = GetFlashlightBrightness(Prisoner()->IsLocallyControlled()) * FlashlightShare;
	if (!FMath::IsNearlyEqual(Beam->Intensity, Brightness, 0.02f * Brightness))
	{
		Beam->SetIntensity(Brightness);
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// G-73: pushing the mine cart

void UCOMP_PrisonerTools::UpdatePush(float DeltaSeconds)
{
	const UWorld* World = GetWorld();
	const ACH_Prisoner* Me = Prisoner();
	if (!World || !Me)
	{
		return;
	}
	const double Now = World->GetTimeSeconds();
	if (Now >= NextCartLook || !World->IsGameWorld())
	{
		// Only who is close to a cart is asked every frame whether he pushes it
		NextCartLook = Now + 0.4 + 0.01 * (GetUniqueID() % 8);
		NearCart.Reset();
		double Nearest = FMath::Square(1000.0);
		for (TActorIterator<ABrakeCart> It(World); It; ++It)
		{
			const double Far = It->GetChassis() ? FVector::DistSquared(It->GetChassis()->GetComponentLocation(), Me->GetActorLocation()) : Nearest;
			if (Far < Nearest)
			{
				Nearest = Far;
				NearCart = *It;
			}
		}
	}

	FRYPushHold Hold;
	ABrakeCart* Cart = NearCart.Get();
	const URYTactileComponent* Tactile = Me->GetTactileComponent();
	const bool bHolds = Cart && Cart->GetChassis() && FVector::DistSquared(Cart->GetChassis()->GetComponentLocation(), Me->GetActorLocation()) < FMath::Square(280.0)
		&& !Me->IsHandsUp() && !Me->IsGettingUp() && !HeldFloppingFish && !(Tactile && Tactile->GetActiveStation()) && ABrakeCart::GetPushHold(Me, Hold);
	// Whoever strikes, or has a line in the water, takes his hands off the cart for it
	const bool bStrikes = EquippedToolSlot > 0 && (ToolSwingTimer > 0.f || (Me->GetPowerTool(EquippedToolSlot) && Me->GetPowerTool(EquippedToolSlot)->IsOn()) || bChargingCast || ActiveFishingBobber
		|| (LastSwingAnimTime >= 0.f && Now - LastSwingAnimTime < 0.9)); // long enough for the next blow
	const bool bHands = bHolds && !bStrikes;

	if (bHolds != bPushHold)
	{
		// The hands are placed after the cart has moved
		if (bHolds && World->IsGameWorld())
		{
			PushedCart = Cart;
			AddTickPrerequisiteActor(Cart);
		}
		else if (ABrakeCart* Old = PushedCart.Get())
		{
			RemoveTickPrerequisiteActor(Old);
			PushedCart.Reset();
		}
	}
	if (bHolds)
	{
		PlacePushHands(Hold, !bPushHold, DeltaSeconds);
	}
	bPushHold = bHolds;
	bPushHands = bHands;

	// G-231: also while the ending of a hand game is still seen: the view stands at the work until then
	const AActor* At = Tactile ? Tactile->GetActiveStation() : nullptr;
	const IRYTactileStation* Station = Tactile ? Cast<IRYTactileStation>(At ? At : Tactile->GetEndingStation()) : nullptr;
	const bool bStow = bHands || (Station && Station->TactilePutsToolAway());
	const float Stowed = bStow ? 1.f : 0.f;
	ToolStow = bToolOnBody ? Stowed : FMath::FInterpConstantTo(ToolStow, Stowed, DeltaSeconds, bStow ? 7.f : (bStrikes ? 10.f : 4.5f));
	const bool bAway = bStow && ToolStow >= 1.f;
	if (bAway != bToolAway)
	{
		bToolAway = bAway;
		RefreshEquippedToolVisuals();
	}
}

void UCOMP_PrisonerTools::PlacePushHands(const FRYPushHold& Hold, bool bStarts, float DeltaSeconds)
{
	const ACH_Prisoner* Me = Prisoner();
	const FTransform Cart = NearCart->GetChassis()->GetComponentTransform();
	const FVector Into = Hold.Into.GetSafeNormal();
	const FVector Up = Cart.GetUnitAxis(EAxis::Z);
	const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.1f);
	// FRYPushHold::Rim is the middle of the iron's top (tub) and lies inside the timber (beam); the palms want the outer upper edge
	const FVector ToEdge = Into * -2.05 + Up * (Hold.bTub ? 0.0 : 2.1);
	for (int32 s = 0; s < 2; ++s)
	{
		FVector At = Cart.InverseTransformPosition(Hold.Rim[s]);
		if (bStarts)
		{
			PushAcross[s] = PushFrom[s] = At.Y;
			PushStep[s] = 1.f;
		}
		else if (PushStep[s] >= 1.f && PushStep[1 - s] >= 1.f && FMath::Abs(At.Y - PushAcross[s]) > 7.0)
		{
			PushFrom[s] = PushAcross[s];
			PushAcross[s] = At.Y;
			PushStep[s] = 0.f;
		}
		PushStep[s] = FMath::Min(1.f, PushStep[s] + Dt / 0.32f);
		At.Y = FMath::Lerp(PushFrom[s], PushAcross[s], static_cast<double>(FMath::SmoothStep(0.f, 1.f, PushStep[s])));
		PushGrip.Edge[s] = Cart.TransformPosition(At) + ToEdge;
		PushGrip.Lift[s] = FMath::Square(FMath::Sin(UE_PI * PushStep[s]));
	}
	PushGrip.Into = Into;
	PushGrip.bTub = Hold.bTub;

	const FVector Walks = Me->GetVelocity();
	const float Speed = static_cast<float>(Walks.Size2D());
	const float Ahead = Hold.Speed - static_cast<float>(FVector::DotProduct(Walks, Into)); // the cart runs away from him
	const float Loose = FMath::Max(1.f - FMath::SmoothStep(0.06f, 0.28f, Hold.Effort), FMath::SmoothStep(15.f, 60.f, Ahead));
	PushGrip.Effort = bStarts ? Hold.Effort : FMath::FInterpTo(PushGrip.Effort, Hold.Effort, Dt, 4.f);
	PushGrip.Loose = bStarts ? Loose : FMath::FInterpTo(PushGrip.Loose, Loose, Dt, 5.f);
	PushGrip.Pace = FMath::FInterpTo(PushGrip.Pace, FMath::Clamp(Speed / 60.f, 0.f, 1.f), Dt, 6.f);
	constexpr float TwoSteps = 125.f; // cm: short steps behind a heavy cart
	PushGrip.Phase = FMath::Fmod(PushGrip.Phase + Speed * Dt * UE_TWO_PI / TwoSteps, UE_TWO_PI);
}

FVector UCOMP_PrisonerTools::UpdatePushLean(float DeltaSeconds)
{
	const ACH_Prisoner* Me = Prisoner();
	const bool bEyes = Me && (Me->IsLocallyControlled() || Me->HasAuthority());
	LeanWeight = FMath::FInterpConstantTo(LeanWeight, bPushHold && bEyes ? 1.f : 0.f, DeltaSeconds, 1.f / 0.32f);
	if (!Me || LeanWeight <= 0.f)
	{
		LeanDrop = LeanPace = 0.f;
		PushLean = FVector::ZeroVector;
		return PushLean;
	}
	if (bPushHold)
	{
		// Crouched his eyes are hardly above the edge already
		const double Above = Me->GetActorLocation().Z + 64.0 - 0.5 * (PushGrip.Edge[0].Z + PushGrip.Edge[1].Z);
		const float Drop = FMath::Min(14.f + 5.f * PushGrip.Effort, static_cast<float>(FMath::Max(0.0, Above - 17.0)));
		LeanDrop = LeanDrop <= 0.f ? Drop : FMath::FInterpTo(LeanDrop, Drop, DeltaSeconds, 5.f);
	}
	LeanPace = FMath::FInterpTo(LeanPace, bPushHold ? PushGrip.Pace : 0.f, DeltaSeconds, 6.f);
	const double Weight = FMath::SmoothStep(0.f, 1.f, LeanWeight);
	const FVector Into = PushGrip.Into.GetSafeNormal2D();
	FVector Lean = (Into * (5.0 + 2.0 * PushGrip.Effort) - FVector(0.0, 0.0, LeanDrop)) * Weight;
	if (Me->IsLocallyControlled())
	{
		// Millimetres: from foot to foot and a dip with each step
		const double Sway = Weight * LeanPace * (0.25 + 0.45 * PushGrip.Effort);
		Lean += FVector::CrossProduct(FVector::UpVector, Into) * (Sway * FMath::Sin(PushGrip.Phase)) + FVector(0.0, 0.0, 0.6 * Sway * FMath::Cos(2.f * PushGrip.Phase));
	}
	PushLean = Me->GetActorQuat().UnrotateVector(Lean);
	return PushLean;
}

void UCOMP_PrisonerTools::StowTool(float DeltaSeconds)
{
	UStaticMeshComponent* Tool = Prisoner()->EquippedToolMesh;
	if (!Tool || bToolOnBody || bToolAway || (ToolStow <= 0.f && !bToolStowed))
	{
		return;
	}
	// A swing or a fight with a fish has just put it somewhere itself
	const bool bPlaced = ToolSwingTimer > 0.f || BlowTime >= 0.f || bChargingCast || ActiveFishingBobber;
	const float Down = FMath::SmoothStep(0.f, 1.f, ToolStow);
	Tool->SetRelativeLocation((bPlaced ? Tool->GetRelativeLocation() : BaseToolRelLoc) + FVector(-6.0, 5.0, -34.0) * Down);
	bToolStowed = ToolStow > 0.f;
}

void UCOMP_PrisonerTools::Debug_Equip(int32 Slot)
{
	if (GetWorld() && !GetWorld()->IsGameWorld() && Slot != EquippedToolSlot)
	{
		EquippedToolSlot = Slot;
		RefreshEquippedToolVisuals();
	}
}

FString UCOMP_PrisonerTools::Debug_PushPicture(float Yaw, float Pitch, float Seconds, float Speed)
{
	ACH_Prisoner* Me = Prisoner();
	UWorld* World = GetWorld();
	if (!Me || !World || World->IsGameWorld() || !Me->FirstPersonCamera || !Me->FirstPersonHands)
	{
		return FString();
	}
	if (!Me->Controller)
	{
		Me->Controller = World->SpawnActor<AAIController>(); // not possessed: only the view is needed
		Me->Controller->SetFlags(RF_Transient);
	}
	const float Dt = 1.f / 60.f;
	FRotator Look = Me->GetControlRotation();
	for (int32 i = 0; i < FMath::Max(1, FMath::RoundToInt(Seconds / Dt)); ++i)
	{
		if (bPushHold)
		{
			Look = FRotator(Pitch, PushGrip.Into.Rotation().Yaw + Yaw, 0.0);
		}
		Me->Controller->SetControlRotation(Look);
		Me->SetActorRotation(FRotator(0.0, Look.Yaw, 0.0));
		Me->GetCharacterMovement()->Velocity = PushGrip.Into * Speed;
		Me->UpdateCrouchCamera(Dt);
		TickComponent(Dt, LEVELTICK_All, nullptr);
	}
	Me->FirstPersonCamera->SetWorldRotation(Look);
	Me->FirstPersonHands->SetOnlyOwnerSee(false);
	return FString::Printf(TEXT("push %d hands %d effort %.2f loose %.2f eye %s lean %s edges %s %s tool shown %d"), bPushHold, bPushHands, PushGrip.Effort, PushGrip.Loose,
		*Me->FirstPersonCamera->GetComponentLocation().ToCompactString(), *PushLean.ToCompactString(), *PushGrip.Edge[0].ToCompactString(), *PushGrip.Edge[1].ToCompactString(),
		Me->EquippedToolMesh && Me->EquippedToolMesh->IsVisible());
}

FString UCOMP_PrisonerTools::Debug_SeatPicture(USkeletalMesh* Look, float Seconds, bool bOwnView, float Yaw, float Pitch, FVector EyeOff)
{
	ACH_Prisoner* Me = Prisoner();
	UWorld* World = GetWorld();
	FRYSeatGrips Grips;
	if (!Me || !World || World->IsGameWorld() || !Me->FirstPersonCamera || !Me->FirstPersonHands || !FRYSeatGrips::Find(Me, Grips))
	{
		return FString();
	}
	const float Dt = 1.f / 30.f;
	USkeletalMeshComponent* Body = Me->GetMesh();
	Body->SetVisibility(!bOwnView, false);
	Me->FirstPersonHands->SetVisibility(false);
	Debug_Equip(0); // ATuktuk::Board does it in the game
	if (bOwnView)
	{
		if (!Me->Controller)
		{
			Me->Controller = World->SpawnActor<AAIController>(); // not possessed: only the view is needed
			Me->Controller->SetFlags(RF_Transient);
		}
		const AGymStation* Gym = AGymStation::SatOn(Me);
		Me->FirstPersonCamera->SetRelativeLocation((Gym ? Gym->GetSeatEye() : ATuktuk::GetSeatEye()) + EyeOff - FVector(0.0, 0.0, Me->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()));
		if (Look)
		{
			Me->FirstPersonHands->SetHandMesh(Look);
		}
		const FRotator Eyes(Pitch, Me->GetActorRotation().Yaw + Yaw, 0.f);
		Me->Controller->SetControlRotation(Eyes);
		for (float T = 0.f; T < Seconds; T += Dt)
		{
			TickComponent(Dt, LEVELTICK_All, nullptr);
		}
		Me->FirstPersonCamera->SetWorldRotation(Eyes);
		Me->FirstPersonHands->SetOnlyOwnerSee(false);
		FString Out;
		for (int32 H = 0; H < 2; ++H)
		{
			const FVector Knuckle = Me->FirstPersonHands->GetBoneLocation(H == 0 ? TEXT("LeftHandMiddle1") : TEXT("RightHandMiddle1"));
			Out += FString::Printf(TEXT("%s knuckle at %s, %.1f cm from its hold; "), H == 0 ? TEXT("left") : TEXT("right"), *Grips.Seat.InverseTransformPosition(Knuckle).ToCompactString(),
				FVector::Dist(Knuckle, Grips.bOn[H] ? Grips.At[H] : Grips.Free));
		}
		return Out + FString::Printf(TEXT("eye %s hands shown %d, on the body %d, scale %s"), *Me->FirstPersonCamera->GetComponentLocation().ToCompactString(), Me->FirstPersonHands->IsVisible(),
			bToolOnBody, *Me->FirstPersonHands->GetComponentScale().ToCompactString());
	}
	if (Look && Body->GetSkeletalMeshAsset() != Look)
	{
		Body->SetSkeletalMeshAsset(Look);
	}
	Body->SetOwnerNoSee(false);
	Body->InitAnim(true);
	double Cost = 0.0;
	int32 Frames = 0;
	for (float T = 0.f; T < Seconds; T += Dt, ++Frames)
	{
		const double Before = FPlatformTime::Seconds();
		Body->TickAnimation(Dt, false);
		Body->RefreshBoneTransforms();
		Cost += FPlatformTime::Seconds() - Before;
	}
	Body->FinalizeBoneTransform();
	// How far each fist's middle is from what it holds, and how straight the arm is
	FString Out;
	for (int32 H = 0; H < 2; ++H)
	{
		const FString Side = H == 0 ? TEXT("Left") : TEXT("Right");
		FTransform Fist;
		FRYHandRig::BodyGrip(Body->GetSkeletalMeshAsset(), Fist, H);
		const FTransform Hand = Body->GetSocketTransform(FName(*(Side + TEXT("Hand"))));
		const FVector Shoulder = Body->GetBoneLocation(FName(*(Side + TEXT("Arm")))), Elbow = Body->GetBoneLocation(FName(*(Side + TEXT("ForeArm"))));
		const FTransform Now2 = Fist * Hand;
		const double Stretch = FVector::Dist(Shoulder, Hand.GetLocation()) / FMath::Max(1.0, FVector::Dist(Shoulder, Elbow) + FVector::Dist(Elbow, Hand.GetLocation()));
		const FVector Off = Now2.GetLocation() - Grips.At[H];
		Out += Grips.bOn[H] ? FString::Printf(TEXT("%s off %.2f cm (along %.2f), %.1f deg, arm %.2f; "), *Side, Off.Size(), Off | Grips.Thumb[H],
			FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(Now2.GetUnitAxis(EAxis::Z) | Grips.Thumb[H], -1.0, 1.0))), Stretch)
			: FString::Printf(TEXT("%s free at %s; "), *Side, *Grips.Seat.InverseTransformPosition(Now2.GetLocation()).ToCompactString());
	}
	const FVector Top = Grips.Seat.InverseTransformPosition(Body->GetBoneLocation(TEXT("Head")));
	return Out + FString::Printf(TEXT("steer %.2f head bone %s, %.4f ms a frame"), Grips.Steer, *Top.ToCompactString(), 1000.0 * Cost / FMath::Max(1, Frames));
}

void UCOMP_PrisonerTools::UpdateRodBend(float DeltaSeconds)
{
	const bool bRod = EquippedToolSlot == Rod + 1;
	if ((!BentRod && !(bRod && ActiveFishingBobber)) || !URYTactileFX::ShowsCosmetics(this) || !Prisoner()->EquippedToolMesh)
	{
		return;
	}
	if (!BentRod)
	{
		BentRod = NewObject<URYBentRod>(GetOwner(), NAME_None, RF_Transient);
		BentRod->SetupAttachment(Prisoner()->EquippedToolMesh);
		BentRod->SetVisibility(false);
		BentRod->RegisterComponent();
	}
	BentRod->UpdateRod(DeltaSeconds, Prisoner()->EquippedToolMesh, bRod ? GetToolMesh(Rod, GetToolLevel(Rod)) : nullptr, bRod ? ActiveFishingBobber.Get() : nullptr, bToolOnBody);
}

void UCOMP_PrisonerTools::TriggerToolSwing()
{
	// The first-person swing peaks when the body clip lands the blow, then settles back
	ToolSwingTimer = SwingContactTime + FirstPersonSwingRecovery;
	// G-167: what he sees begins where the tool is now and takes its time to come home; the timer alone says when he may strike again
	BlowTime = 0.f;
	BlowSlot = EquippedToolSlot;
	bDrawsTool = false;
	if (const UStaticMeshComponent* Tool = Prisoner()->EquippedToolMesh)
	{
		BlowFromLoc = Tool->GetRelativeLocation() - BaseToolRelLoc;
		BlowFromTurn = (Tool->GetRelativeRotation() - BaseToolRelRot).GetNormalized();
	}
}

void UCOMP_PrisonerTools::ShowBlow(float DeltaSeconds)
{
	BlowTime += DeltaSeconds * GetSwingPace();
	const bool bRod = EquippedToolSlot == Rod + 1;
	const FBlow& Blow = bDrawsTool ? DrawBlow : bRod ? (ActiveFishingBobber ? HookBlow : CastBlow) : Prisoner()->GetPowerTool(EquippedToolSlot) ? NetBlow // no other machine strikes
		: EquippedToolSlot == Axe + 1 ? ChopBlow : DigBlow;
	const float Back = SwingContactTime * BlowBack;
	FVector Loc = Blow.HitLoc;
	FRotator Turn = Blow.HitTurn;
	if (BlowTime < Back)
	{
		const float Part = FMath::InterpEaseOut(0.f, 1.f, BlowTime / Back, 2.f);
		Loc = FMath::Lerp(BlowFromLoc, Blow.BackLoc, static_cast<double>(Part));
		Turn = FMath::Lerp(BlowFromTurn, Blow.BackTurn, Part);
	}
	else if (BlowTime < SwingContactTime)
	{
		const float Part = FMath::Pow((BlowTime - Back) / (SwingContactTime - Back), 1.9f); // faster and faster
		Loc = FMath::Lerp(Blow.BackLoc, Blow.HitLoc, static_cast<double>(Part));
		Turn = FMath::Lerp(Blow.BackTurn, Blow.HitTurn, Part);
	}
	else if (bRod && !bDrawsTool)
	{
		BlowTime = BlowTime < SwingContactTime + FirstPersonSwingRecovery ? BlowTime : -1.f; // from here the rod finds back by itself (UpdateToolSwing)
	}
	else
	{
		const float Part = FMath::SmoothStep(0.f, 1.f, (BlowTime - SwingContactTime) / BlowHome);
		Loc = Blow.HitLoc * (1.0 - Part);
		Turn = Blow.HitTurn * (1.f - Part);
		BlowTime = Part < 1.f ? BlowTime : -1.f;
	}
	Prisoner()->EquippedToolMesh->SetRelativeLocation(BaseToolRelLoc + Loc);
	Prisoner()->EquippedToolMesh->SetRelativeRotation(BaseToolRelRot + Turn);
}

void UCOMP_PrisonerTools::UpdateToolSwing(float DeltaSeconds)
{
	if (const URYTactileComponent* Tactile = Prisoner()->GetTactileComponent(); Tactile && Tactile->GetHitStopRemaining() > 0.f)
	{
		DeltaSeconds *= 0.05f; // G-15: hit-stop, the swing all but freezes for a moment
	}
	if (!Prisoner()->EquippedToolMesh)
	{
		return;
	}

	// 0) Spin the fishing rod reel & crank during cast charge, flight payout, and reeling
	if (Prisoner()->ToolReelMesh && EquippedToolSlot == 3 && Prisoner()->ToolReelMesh->IsVisible())
	{
		Prisoner()->ToolHooksMesh->SetVisibility(!ActiveFishingBobber); // G-86: they are out with the line
		float SpinRateDegPerSec = 0.f;
		if (bChargingCast)
		{
			SpinRateDegPerSec = -160.f;
		}
		else if (ActiveFishingBobber)
		{
			// G-158: in the fight the bobber knows; backwards when the fish takes line out
			SpinRateDegPerSec = ActiveFishingBobber->BobberState == EFishingBobberState::Flying ? -1140.f : ActiveFishingBobber->GetReelTurn();
		}

		if (!FMath::IsNearlyZero(SpinRateDegPerSec))
		{
			ReelSpinAngle = FMath::Fmod(ReelSpinAngle + SpinRateDegPerSec * DeltaSeconds, 360.f);
			Prisoner()->ToolReelMesh->SetRelativeRotation(FRotator(0.f, 0.f, ReelSpinAngle));
		}
	}

	// On the body the tool is fixed in the hand; the motions below are for the first-person view only
	if (bToolOnBody)
	{
		ToolSwingTimer = FMath::Max(0.f, ToolSwingTimer - DeltaSeconds * GetSwingPace());
		if (bChargingCast && EquippedToolSlot == 3)
		{
			CastChargeAlpha = FMath::Min(1.f, CastChargeAlpha + DeltaSeconds * 0.95f);
		}
		return;
	}

	// 1) Fishing rod charge wind-up while holding Left Click
	if (bChargingCast && EquippedToolSlot == 3)
	{
		CastChargeAlpha = FMath::Min(1.f, CastChargeAlpha + DeltaSeconds * 0.95f);
		FRotator ChargeRot = BaseToolRelRot;
		ChargeRot.Pitch += CastChargeAlpha * 32.f;
		FVector ChargeLoc = BaseToolRelLoc + FVector(-CastChargeAlpha * 8.f, 0.f, CastChargeAlpha * 6.f);
		Prisoner()->EquippedToolMesh->SetRelativeLocation(ChargeLoc);
		Prisoner()->EquippedToolMesh->SetRelativeRotation(ChargeRot);
		return;
	}

	// 2) Punchy Hurda-Pop swing curve: back, a fast snap forward, home again
	ToolSwingTimer = FMath::Max(0.f, ToolSwingTimer - DeltaSeconds * GetSwingPace());
	if (BlowTime >= 0.f && BlowSlot != EquippedToolSlot)
	{
		BlowTime = -1.f; // another tool in his hands meanwhile
		Prisoner()->EquippedToolMesh->SetRelativeLocationAndRotation(BaseToolRelLoc, BaseToolRelRot);
	}
	if (BlowTime < 0.f)
	{
		if (const UCOMP_PowerTool* Power = Prisoner()->GetPowerTool(EquippedToolSlot)) // G-83, G-84
		{
			Prisoner()->EquippedToolMesh->SetRelativeTransform(Power->GetViewPose(BaseToolRelLoc, BaseToolRelRot, HeldToolSetups[EquippedToolSlot - 1].ViewScale));
			return;
		}
		// The rod in a fight, first-person
		if (EquippedToolSlot == 3 && ActiveFishingBobber && ActiveFishingBobber->IsReelingForDisplay())
		{
			const float T = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.f;
			// G-15: it trembles with the line's tension and is dragged to the side the fish pulls. G-158: down when it dives, up in the heave;
			// the bend itself is URYBentRod's, a model that cannot bend leans more instead
			const FFishFight& Fight = ActiveFishingBobber->GetFight();
			const float Tension = ActiveFishingBobber->LineTension;
			const float Pull = ActiveFishingBobber->FishPull;
			const float Stiff = BentRod && BentRod->IsBent() ? 0.35f : 1.f;
			const float TugFreq = 12.f + Tension * 10.f;
			const float Tug = Fight.GetPhase() == EFishPhase::Slack ? 0.3f : 1.f;
			FRotator ReelRot = BaseToolRelRot;
			ReelRot.Pitch += -4.f + Tension * 10.f * Stiff - Fight.GetDepth() * 9.f + Fight.GetLift() * 16.f + FMath::Sin(T * TugFreq) * (0.8f + Tension * 2.4f) * Tug;
			ReelRot.Roll += FMath::Cos(T * (TugFreq * 0.7f)) * (0.7f + Tension * 1.8f) * Tug;
			ReelRot.Yaw += Pull * (6.f + 8.f * Tension);
			ReelRot.Roll += Pull * 9.f;
			const float Follow = FMath::Min(1.f, DeltaSeconds * 16.f);
			Prisoner()->EquippedToolMesh->SetRelativeRotation(FMath::Lerp(Prisoner()->EquippedToolMesh->GetRelativeRotation(), ReelRot, Follow));
			Prisoner()->EquippedToolMesh->SetRelativeLocation(FMath::Lerp(Prisoner()->EquippedToolMesh->GetRelativeLocation(), BaseToolRelLoc + FVector(-Tension * 3.5f, 0.f, Tension * 2.0f), Follow));
		}
		else if (EquippedToolSlot == 3 && !Prisoner()->EquippedToolMesh->GetRelativeRotation().Equals(BaseToolRelRot, 0.1f))
		{
			// G-158: back to rest after the fight, not stuck where the fish left it
			const float Back = FMath::Min(1.f, DeltaSeconds * 9.f);
			Prisoner()->EquippedToolMesh->SetRelativeRotation(FMath::Lerp(Prisoner()->EquippedToolMesh->GetRelativeRotation(), BaseToolRelRot, Back));
			Prisoner()->EquippedToolMesh->SetRelativeLocation(FMath::Lerp(Prisoner()->EquippedToolMesh->GetRelativeLocation(), BaseToolRelLoc, Back));
		}
		return;
	}
	ShowBlow(DeltaSeconds);
}
