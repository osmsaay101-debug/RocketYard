#include "Player/COMP_PrisonerTools.h"

#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_Stamina.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "Cave/CaveCarvableWall.h"
#include "Cave/CaveDiggableGrid.h"
#include "Cave/CaveEmbeddedFindActor.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Net/UnrealNetwork.h"
#include "UI/ItemUpgradePreviewStage.h"
#include "UObject/ConstructorHelpers.h"
#include "WorkStations/CaughtSeaActor.h"
#include "WorkStations/ChoppableTree.h"
#include "WorkStations/FarmCropPlot.h"
#include "WorkStations/FishingBobber.h"
#include "WorkStations/MineElevator.h"
#include "WorkStations/MineOreNode.h"
#include "WorkStations/VoxelMineGrid.h"
#include "WorkStations/RYWorkCoopSubsystem.h"
#include "Animation/RYAnimNotify_ToolContact.h"
#include "Tactile/RYTactileComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/PlayerController.h"
#include "Player/RYImpactCameraShake.h"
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
	};

	const FHeldToolSetup HeldToolSetups[4] = {
		{ FVector(0.f, 0.f, 20.f),    0.65f, 0.34f, FVector(43.f, 21.f, -17.f), FVector(4.f, 34.f, -40.f) }, // PickAxe
		{ FVector(-15.2f, 0.f, 36.f), 0.75f, 0.36f, FVector(43.f, 21.f, -17.f), FVector(4.f, 34.f, -40.f) }, // Hoe
		{ FVector(-6.2f, -3.f, 20.f), 0.70f, 0.34f, FVector(43.f, 21.f, -17.f), FVector(4.f, 34.f, -40.f) }, // FishingRod
		// G-01: the forearm rises from below the view (it ran out sideways to the right edge before)
		{ FVector(0.f, 0.f, 6.5f),    0.68f, 0.44f, FVector(38.f, 18.f, -17.f), FVector(34.f, 52.f, -36.f) }, // Flashlight
	};

	// Grip frame under the palm relative to the RightHand bone (+Z toward the thumb, +X along the knuckles).
	// The imported skeleton carries a x100 bone scale, hence the tiny offset and the 0.01 scale.
	const FName RightHandBone(TEXT("RightHand"));
	const FTransform HandGrip(FQuat(0.40571f, -0.35477f, -0.56961f, 0.62055f).GetNormalized(),
		FVector(-0.041553f, -0.105708f, -0.080088f), FVector(0.01f));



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

	static ConstructorHelpers::FObjectFinder<UStaticMesh> FPArmFinder(TEXT("/Game/Art/Characters/Rigged/SM_Prisoner_V3_FPArm.SM_Prisoner_V3_FPArm"));
	if (FPArmFinder.Succeeded()) { FirstPersonArm_Shaft = FPArmFinder.Object; }
	static ConstructorHelpers::FObjectFinder<UStaticMesh> FPArmFlashFinder(TEXT("/Game/Art/Characters/Rigged/SM_Prisoner_V3_FPArm_Flash.SM_Prisoner_V3_FPArm_Flash"));
	if (FPArmFlashFinder.Succeeded()) { FirstPersonArm_Flashlight = FPArmFlashFinder.Object; }

	static ConstructorHelpers::FObjectFinder<UStaticMesh> PickAxeFinder(TEXT("/Game/Art/Tools/SM_Tool_PickAxe.SM_Tool_PickAxe"));
	if (PickAxeFinder.Succeeded()) { ToolMesh_PickAxe = PickAxeFinder.Object; }
	static ConstructorHelpers::FObjectFinder<UStaticMesh> HoeFinder(TEXT("/Game/Art/Tools/SM_Tool_Hoe.SM_Tool_Hoe"));
	if (HoeFinder.Succeeded()) { ToolMesh_Hoe = HoeFinder.Object; }
	static ConstructorHelpers::FObjectFinder<UStaticMesh> RodFinder(TEXT("/Game/Art/Tools/SM_Tool_FishingRod.SM_Tool_FishingRod"));
	if (RodFinder.Succeeded()) { ToolMesh_FishingRod = RodFinder.Object; }
	static ConstructorHelpers::FObjectFinder<UStaticMesh> ReelFinder(TEXT("/Game/Art/Tools/SM_FishingRod_Reel.SM_FishingRod_Reel"));
	if (ReelFinder.Succeeded()) { ToolMesh_FishingReel = ReelFinder.Object; }
	static ConstructorHelpers::FObjectFinder<UStaticMesh> FlashFinder(TEXT("/Game/Art/Tools/SM_Tool_Flashlight.SM_Tool_Flashlight"));
	if (FlashFinder.Succeeded()) { ToolMesh_Flashlight = FlashFinder.Object; }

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
	SwingContactTime = FMath::Clamp(URYAnimNotify_ToolContact::FindContactTime(ToolSwingAnim, SwingContactTime), 0.05f, 0.6f);
	// G-05: the dig clip's pick lands at frame 11 of 30 fps; played faster so the blow comes when the swing's would
	DigClipRate = FMath::Clamp(URYAnimNotify_ToolContact::FindContactTime(DigSwingAnim, 11.f / 30.f) / SwingContactTime, 0.5f, 3.f);
	if (Prisoner()->HasAuthority())
	{
		if (ToolLevels.Num() < 4)
		{
			ToolLevels = { 1, 1, 1, 1 };
		}
		ApplyToolLevelEffects();
	}
}

void UCOMP_PrisonerTools::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(UCOMP_PrisonerTools, EquippedToolSlot);
	DOREPLIFETIME(UCOMP_PrisonerTools, bFlashlightOn);
	DOREPLIFETIME(UCOMP_PrisonerTools, bPickAxeInAxeMode);
	DOREPLIFETIME(UCOMP_PrisonerTools, ActiveFishingBobber);
	DOREPLIFETIME(UCOMP_PrisonerTools, HeldFloppingFish);
	DOREPLIFETIME(UCOMP_PrisonerTools, ToolLevels);
	DOREPLIFETIME_CONDITION(UCOMP_PrisonerTools, HarvestStalk, COND_OwnerOnly);
	DOREPLIFETIME_CONDITION(UCOMP_PrisonerTools, HarvestSequence, COND_OwnerOnly);
	DOREPLIFETIME_CONDITION(UCOMP_PrisonerTools, HarvestStep, COND_OwnerOnly);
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

	// ---- a fish in the hand: slap it still
	if (const ACaughtSeaActor* Fish = HeldFloppingFish.Get(); IsValid(Fish) && Fish->IsLivingFish())
	{
		const int32 Left = FMath::Max(0, Fish->GetSlapsRemaining());
		Out.Title = INVTEXT("BALIK - SERSEMLET");
		Out.Subtitle = INVTEXT("Cirpiniyor, elinden kacmasin");
		Out.Progress = FMath::Clamp(1.f - Left / 2.f, 0.f, 1.f);
		Out.ProgressText = FText::FromString(FString::Printf(TEXT("%d vurus kaldi"), Left));
		SetStatus(INVTEXT("Cirpiniyor! Vur!"), ERYTactileHudTone::Warn);
		AddControl(INVTEXT("LMB"), INVTEXT("Tokatla"), true);
		return true;
	}

	// ---- fishing: the cast, the wait, the bite and the fight
	if (EquippedToolSlot == 3)
	{
		// a bobber that is going (landed, snapped: hidden for its last moment) shows nothing more
		const AFishingBobber* Bobber = ActiveFishingBobber.Get();
		if (!IsValid(Bobber) || Bobber->IsHidden())
		{
			Bobber = nullptr;
		}
		if (!Bobber)
		{
			if (!bChargingCast)
			{
				return false;
			}
			const float Charge = FMath::Clamp(CastChargeAlpha, 0.f, 1.f);
			Out.Title = INVTEXT("OLTA - ATIS");
			Out.Subtitle = INVTEXT("Ne kadar beklersen o kadar uzaga");
			AddMeter(INVTEXT("ATIS GUCU"), Charge, Charge >= 0.95f ? ERYTactileHudTone::Good : ERYTactileHudTone::Neutral, 0.7f, 1.f,
				FString::Printf(TEXT("%d%%"), FMath::RoundToInt(Charge * 100.f)));
			SetStatus(Charge >= 0.95f ? INVTEXT("Tam guc! Birak!") : INVTEXT("Gucleniyor..."), Charge >= 0.95f ? ERYTactileHudTone::Good : ERYTactileHudTone::Neutral);
			AddControl(INVTEXT("LMB"), INVTEXT("Basili tut, birakinca at"), true);
			return true;
		}
		if (Bobber->IsReelingForDisplay())
		{
			const float Speed = FMath::Clamp(Bobber->ReelSpeed, 0.f, 1.f);
			const float Tension = FMath::Clamp(Bobber->LineTension, 0.f, 1.f);
			const float Danger = FMath::Clamp(Bobber->EscapeDanger, 0.f, 1.f);
			const float Pull = Bobber->FishPull;
			const float Counter = Bobber->GetCounterForViewYaw(Me->GetControlRotation().Yaw);
			const bool bSlow = Speed < 0.32f;
			const bool bFast = Speed > 0.68f;
			Out.Title = INVTEXT("OLTA - CEKISME");
			Out.Subtitle = Bobber->RolledCatchType == ESeaCatchType::YellowBoot ? INVTEXT("Agir bir sey takildi...")
				: (Bobber->RolledCatchType == ESeaCatchType::GoldNecklace ? INVTEXT("Parlak bir sey takildi!") : INVTEXT("Balik oltada!"));
			Out.Progress = FMath::Clamp(Bobber->ReelProgress, 0.f, 1.f);
			Out.ProgressText = FText::FromString(FString::Printf(TEXT("Kiyiya %d%%"), FMath::RoundToInt(Out.Progress * 100.f)));
			AddMeter(INVTEXT("MAKARA HIZI"), Speed, (bSlow || bFast) ? ERYTactileHudTone::Warn : ERYTactileHudTone::Good, 0.32f, 0.68f,
				bSlow ? FString(TEXT("YAVAS")) : (bFast ? FString(TEXT("HIZLI")) : FString(TEXT("DENGE"))));
			AddMeter(INVTEXT("MISINA GERGINLIGI"), Tension, Tension > 0.8f ? ERYTactileHudTone::Bad : (Tension > 0.55f ? ERYTactileHudTone::Warn : ERYTactileHudTone::Good),
				0.f, 0.55f, FString::Printf(TEXT("%d%%"), FMath::RoundToInt(Tension * 100.f)));
			AddMeter(INVTEXT("KACMA"), Danger, Danger > 0.7f ? ERYTactileHudTone::Bad : (Danger > 0.35f ? ERYTactileHudTone::Warn : ERYTactileHudTone::Neutral),
				-1.f, -1.f, FString::Printf(TEXT("%d%%"), FMath::RoundToInt(Danger * 100.f)));
			const bool bPulling = FMath::Abs(Pull) >= 0.15f;
			if (Tension > 0.8f)
			{
				SetStatus(INVTEXT("Dikkat: misina kopacak!"), ERYTactileHudTone::Bad);
			}
			else if (Danger > 0.7f)
			{
				SetStatus(INVTEXT("Balik kacmak uzere!"), ERYTactileHudTone::Bad);
			}
			else if (bPulling && Counter < 0.5f)
			{
				// the fish pulling right (+) is countered by looking left of the line
				SetStatus(Pull > 0.f ? INVTEXT("Balik saga cekiyor - sola bak!") : INVTEXT("Balik sola cekiyor - saga bak!"), ERYTactileHudTone::Warn);
			}
			else if (bSlow)
			{
				SetStatus(INVTEXT("Cok yavas! Sar!"), ERYTactileHudTone::Warn);
			}
			else if (bFast)
			{
				SetStatus(INVTEXT("Cok hizli! Gevset!"), ERYTactileHudTone::Warn);
			}
			else
			{
				SetStatus(bPulling ? INVTEXT("Karsi koyuyorsun, sar!") : INVTEXT("Dengede, sar!"), ERYTactileHudTone::Good);
			}
			AddControl(INVTEXT("LMB"), bFast ? INVTEXT("Birak: makara yavaslar") : INVTEXT("Basili tut: sar"), bSlow);
			AddControl(INVTEXT("Mouse"), INVTEXT("Cekisin tersine bak"), bPulling && Counter < 0.5f);
			return true;
		}
		switch (Bobber->BobberState)
		{
		case EFishingBobberState::Flying:
			Out.Title = INVTEXT("OLTA");
			SetStatus(INVTEXT("Olta havada..."), ERYTactileHudTone::Neutral);
			AddControl(INVTEXT("LMB"), INVTEXT("Misinayi geri sar"), false);
			return true;
		case EFishingBobberState::Floating:
			Out.Title = INVTEXT("OLTA");
			Out.Subtitle = INVTEXT("Mantar batinca hemen tikla");
			SetStatus(INVTEXT("Bekle... sabir"), ERYTactileHudTone::Neutral);
			AddControl(INVTEXT("LMB"), INVTEXT("Misinayi geri sar"), false);
			return true;
		case EFishingBobberState::Biting:
			Out.Title = INVTEXT("OLTA");
			Out.Subtitle = INVTEXT("Mantar batti!");
			SetStatus(INVTEXT("ISIRDI! Hemen tikla!"), ERYTactileHudTone::Good);
			AddControl(INVTEXT("LMB"), INVTEXT("Tak ve sar"), true);
			return true;
		default:
			return false;
		}
	}

	// ---- the pickaxe / axe: the last ore node or tree this prisoner's own blow landed on (a few seconds)
	const AActor* Target = HudToolTarget.Get();
	const float SinceHit = static_cast<float>(Now - HudToolHitTime);
	if (!Target || EquippedToolSlot != 1 || SinceHit > 5.f || FVector::DistSquared(Target->GetActorLocation(), Me->GetActorLocation()) > FMath::Square(700.f))
	{
		return false;
	}
	const bool bFresh = SinceHit < 1.1f;

	if (const AMineOreNode* Ore = Cast<AMineOreNode>(Target))
	{
		if (bPickAxeInAxeMode && !Ore->bIsDepleted)
		{
			return false; // the axe side is forward: not mining any more
		}
		const int32 MaxHits = FMath::Max(1, Ore->MaxHits);
		const int32 Left = FMath::Clamp(Ore->CurrentHits, 0, MaxHits);
		const float Health = static_cast<float>(Left) / MaxHits;
		Out.Title = INVTEXT("MADEN - CEVHER");
		Out.Subtitle = FText::FromString(FString::Printf(TEXT("%s: parlayan damara vur"), *Ore->OreDisplayName.ToString()));
		Out.Progress = Ore->bIsDepleted ? 1.f : 1.f - Health;
		Out.ProgressText = FText::FromString(FString::Printf(TEXT("%d/%d"), MaxHits - Left, MaxHits));
		AddMeter(INVTEXT("CEVHER"), Ore->bIsDepleted ? 0.f : Health, Health <= 0.4f ? ERYTactileHudTone::Good : ERYTactileHudTone::Neutral, -1.f, -1.f,
			FString::Printf(TEXT("%d vurus"), Left));
		if (HudToolHitKind == 1 && HudToolHitStreak > 1)
		{
			AddMeter(INVTEXT("SERI"), FMath::Min(1.f, HudToolHitStreak / 5.f), ERYTactileHudTone::Good, -1.f, -1.f, FString::Printf(TEXT("x%d"), HudToolHitStreak));
		}
		if (Ore->bIsDepleted || HudToolHitKind == 2)
		{
			SetStatus(INVTEXT("Parcalandi! Cevheri topla"), ERYTactileHudTone::Good);
		}
		else if (bFresh && HudToolHitKind == 1)
		{
			SetStatus(HudToolHitStreak > 1 ? INVTEXT("Guclu vurus! Seri!") : INVTEXT("Guclu vurus!"), ERYTactileHudTone::Good);
		}
		else if (bFresh)
		{
			SetStatus(INVTEXT("Siradan vurus - damara nisan al"), ERYTactileHudTone::Warn);
		}
		else
		{
			SetStatus(INVTEXT("Parlayan damari bul"), ERYTactileHudTone::Neutral);
		}
		AddControl(INVTEXT("LMB"), INVTEXT("Kazmayla vur"), true);
		AddControl(INVTEXT("Mouse"), INVTEXT("Parlayan damara nisan al"), false);
		return true;
	}

	if (const AChoppableTree* Tree = Cast<AChoppableTree>(Target))
	{
		const bool bFalling = Tree->TreeState == ETreeState::Falling;
		if (Tree->TreeState != ETreeState::Standing && !bFalling && SinceHit > 2.f)
		{
			return false;
		}
		if (!bPickAxeInAxeMode && !bFalling)
		{
			return false; // the pick side is forward: not chopping any more
		}
		const int32 MaxHealth = FMath::Max(1, Tree->MaxHealth);
		const int32 Health = FMath::Clamp(Tree->CurrentHealth, 0, MaxHealth);
		const float Depth = bFalling ? 1.f : Tree->GetNotchDepth();
		Out.Title = INVTEXT("AGAC - KESIM");
		Out.Subtitle = INVTEXT("Ritmi tut, hedefe vur");
		Out.Progress = Depth;
		Out.ProgressText = FText::FromString(FString::Printf(TEXT("Centik %d%%"), FMath::RoundToInt(Depth * 100.f)));
		AddMeter(INVTEXT("GOVDE"), static_cast<float>(Health) / MaxHealth, Health <= MaxHealth / 4 ? ERYTactileHudTone::Good : ERYTactileHudTone::Neutral,
			-1.f, -1.f, FString::Printf(TEXT("%d"), Health));
		// The beat: the next swing is best between RhythmMinGap and RhythmMaxGap after the last one (this machine's clock)
		const float MinGap = FMath::Max(0.05f, Tree->RhythmMinGap);
		const float MaxGap = FMath::Max(MinGap + 0.05f, Tree->RhythmMaxGap);
		const float Span = MaxGap * 1.5f;
		const bool bTooSoon = SinceHit < MinGap;
		const bool bOnBeat = !bTooSoon && SinceHit <= MaxGap;
		// the blow's own word shows only briefly, so "Bekle..." and "Simdi vur!" get their time in the beat
		const bool bJustChopped = SinceHit < FMath::Min(0.4f, MinGap * 0.7f);
		AddMeter(INVTEXT("RITIM"), SinceHit / Span, bTooSoon ? ERYTactileHudTone::Bad : (bOnBeat ? ERYTactileHudTone::Good : ERYTactileHudTone::Neutral),
			MinGap / Span, MaxGap / Span, bTooSoon ? FString(TEXT("BEKLE")) : (bOnBeat ? FString(TEXT("SIMDI")) : FString(TEXT("-"))));
		if (bFalling || HudToolHitKind == 3)
		{
			SetStatus(INVTEXT("Devriliyor! Cekil!"), ERYTactileHudTone::Good);
		}
		else if (bJustChopped && HudToolHitKind == 2)
		{
			SetStatus(INVTEXT("Acele ettin - balta kaydi!"), ERYTactileHudTone::Bad);
		}
		else if (bJustChopped && HudToolHitKind == 1)
		{
			SetStatus(INVTEXT("Kritik! Tam hedefe!"), ERYTactileHudTone::Good);
		}
		else if (bOnBeat)
		{
			SetStatus(INVTEXT("Simdi vur!"), ERYTactileHudTone::Good);
		}
		else if (bTooSoon)
		{
			SetStatus(INVTEXT("Bekle..."), ERYTactileHudTone::Warn);
		}
		else
		{
			SetStatus(INVTEXT("Isaretli hedefe vur"), ERYTactileHudTone::Neutral);
		}
		AddControl(INVTEXT("LMB"), INVTEXT("Baltayla vur"), bOnBeat);
		AddControl(INVTEXT("Mouse"), INVTEXT("Isaretli hedefe nisan al"), false);
		return true;
	}
	return false;
}

void UCOMP_PrisonerTools::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

	// F5-06: the corn order runs out on the server clock
	if (HarvestStalk && GetOwner() && GetOwner()->HasAuthority() && GetWorld()
		&& GetWorld()->GetTimeSeconds() - HarvestStartTime > static_cast<double>(HarvestTimeLimit))
	{
		EndCornHarvest(false, TEXT("Gec kaldin, kocan kurudu!"));
	}

	// G-15: a knocked-down prisoner lets go of the fish (server)
	if (HeldFloppingFish && Prisoner()->bIsTased && GetOwner() && GetOwner()->HasAuthority())
	{
		HeldFloppingFish->DropFromHolder(Prisoner());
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
	UpdateToolSwing(DeltaTime);
	UpdateFirstPersonArm();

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
		if (Cast<AVoxelMineGrid>(Hit.GetActor()))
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

int32 UCOMP_PrisonerTools::GetToolLevel(int32 ToolIndex) const
{
	if (ToolLevels.IsValidIndex(ToolIndex))
	{
		return FMath::Clamp(ToolLevels[ToolIndex], 1, MaxToolLevel);
	}
	return 1;
}

void UCOMP_PrisonerTools::GetUpgradeCostForNextLevel(int32 CurrentLevel, int32& OutWood, int32& OutMetal, int32& OutCash)
{
	switch (CurrentLevel)
	{
	case 1:  OutWood = 10; OutMetal = 4;  OutCash = 50;  break;
	case 2:  OutWood = 20; OutMetal = 8;  OutCash = 120; break;
	case 3:  OutWood = 30; OutMetal = 14; OutCash = 250; break;
	case 4:  OutWood = 45; OutMetal = 22; OutCash = 450; break;
	default: OutWood = 0;  OutMetal = 0;  OutCash = 0;   break;
	}
}

bool UCOMP_PrisonerTools::CanAffordToolUpgrade(int32 ToolIndex, int32& OutHaveWood, int32& OutHaveMetal, int32& OutHaveCash) const
{
	OutHaveWood = 0;
	OutHaveMetal = 0;
	OutHaveCash = 0;
	const int32 CurLv = GetToolLevel(ToolIndex);
	if (CurLv >= MaxToolLevel || !Prisoner()->StashComponent)
	{
		return false;
	}
	// CountItem also answers for the admin "all items, unlimited" cheat (G-13)
	OutHaveWood = Prisoner()->StashComponent->CountItem(false, FName(TEXT("Wood")));
	OutHaveMetal = Prisoner()->StashComponent->CountItem(false, FName(TEXT("MetalSupport")));
	OutHaveCash = Prisoner()->StashComponent->PersonalBlackMarketCoins;

	int32 ReqWood = 0, ReqMetal = 0, ReqCash = 0;
	GetUpgradeCostForNextLevel(CurLv, ReqWood, ReqMetal, ReqCash);
	return (OutHaveWood >= ReqWood && OutHaveMetal >= ReqMetal && OutHaveCash >= ReqCash);
}

UStaticMesh* UCOMP_PrisonerTools::GetToolPreviewMesh(int32 ToolIndex, UStaticMesh*& OutOptionalReelMesh) const
{
	OutOptionalReelMesh = nullptr;
	switch (ToolIndex)
	{
	case 0: return ToolMesh_PickAxe.Get();
	case 1: return ToolMesh_Hoe.Get();
	case 2:
		OutOptionalReelMesh = ToolMesh_FishingReel.Get();
		return ToolMesh_FishingRod.Get();
	case 3: return ToolMesh_Flashlight.Get();
	default: return ToolMesh_PickAxe.Get();
	}
}

void UCOMP_PrisonerTools::Server_UpgradeTool_Implementation(int32 ToolIndex)
{
	if (!Prisoner()->HasAuthority() || ToolIndex < 0 || ToolIndex >= 4 || !Prisoner()->StashComponent)
	{
		return;
	}
	if (ToolLevels.Num() < 4)
	{
		ToolLevels = { 1, 1, 1, 1 };
	}
	const int32 CurLv = GetToolLevel(ToolIndex);
	if (CurLv >= MaxToolLevel)
	{
		return;
	}

	int32 HaveWood = 0, HaveMetal = 0, HaveCash = 0;
	if (!CanAffordToolUpgrade(ToolIndex, HaveWood, HaveMetal, HaveCash))
	{
		return;
	}

	int32 ReqWood = 0, ReqMetal = 0, ReqCash = 0;
	GetUpgradeCostForNextLevel(CurLv, ReqWood, ReqMetal, ReqCash);

	// TakeItem uses nothing up under the admin "all items, unlimited" cheat (G-13)
	Prisoner()->StashComponent->TakeItem(false, FName(TEXT("Wood")), ReqWood);
	Prisoner()->StashComponent->TakeItem(false, FName(TEXT("MetalSupport")), ReqMetal);
	Prisoner()->StashComponent->PersonalBlackMarketCoins = FMath::Max(0, Prisoner()->StashComponent->PersonalBlackMarketCoins - ReqCash);

	ToolLevels[ToolIndex] = FMath::Clamp(CurLv + 1, 1, MaxToolLevel);
	ApplyToolLevelEffects();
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
		Prisoner()->FlashlightBeam->SetIntensity(GetFlashlightLumens(Prisoner()->IsLocallyControlled()));
		Prisoner()->FlashlightBeam->SetAttenuationRadius(FlashlightRadius * Mult);
		Prisoner()->FlashlightBeam->SetOuterConeAngle(FMath::Clamp(36.f + (GetToolLevel(3) - 1) * 5.f, 36.f, 58.f));
	}
	RefreshEquippedToolVisuals();
}

void UCOMP_PrisonerTools::Multicast_PlayToolSwing_Implementation(bool bDig)
{
	LastSwingAnimTime = GetWorld() ? GetWorld()->GetTimeSeconds() : -1.f;
	bLastSwingWasDig = bDig && DigSwingAnim;
	if (bLastSwingWasDig)
	{
		Prisoner()->PlayOneShot(DigSwingAnim, DigClipRate);
	}
	else
	{
		Prisoner()->PlayOneShot(ToolSwingAnim);
	}
}

void UCOMP_PrisonerTools::HandleEquipSlot1() { Server_EquipToolSlot(EquippedToolSlot == 1 ? 0 : 1); }

void UCOMP_PrisonerTools::HandleEquipSlot2() { Server_EquipToolSlot(EquippedToolSlot == 2 ? 0 : 2); }

void UCOMP_PrisonerTools::HandleEquipSlot3() { Server_EquipToolSlot(EquippedToolSlot == 3 ? 0 : 3); }

void UCOMP_PrisonerTools::HandleEquipSlot4() { Server_EquipToolSlot(EquippedToolSlot == 4 ? 0 : 4); }

void UCOMP_PrisonerTools::HandleHolster()    { Server_EquipToolSlot(0); }

void UCOMP_PrisonerTools::HandleToggleFlashlight() { Server_ToggleFlashlight(); }

void UCOMP_PrisonerTools::HandleSecondaryUse()
{
	if (URYTactileComponent* Tactile = Prisoner()->GetTactileComponent(); Tactile && !Prisoner()->bIsTased && Tactile->LocalHandleInput(ERYTactileAction::AltPress))
	{
		return;
	}
	if (HarvestStalk != nullptr && !Prisoner()->bIsTased)
	{
		Server_HarvestClick(true);
	}
}

void UCOMP_PrisonerTools::HandleSecondaryUseRelease()
{
	if (URYTactileComponent* Tactile = Prisoner()->GetTactileComponent())
	{
		Tactile->LocalHandleInput(ERYTactileAction::AltRelease);
	}
}

FText UCOMP_PrisonerTools::GetHarvestLabel() const
{
	FString Label = TEXT("MISIR KOPAR:");
	for (int32 i = 0; i < HarvestSequence.Num(); ++i)
	{
		const TCHAR* Name = HarvestSequence[i] ? TEXT("SAG") : TEXT("SOL");
		if (i < HarvestStep)
		{
			Label += TEXT(" -");
		}
		else if (i == HarvestStep)
		{
			Label += FString::Printf(TEXT(" [%s]"), Name);
		}
		else
		{
			Label += FString::Printf(TEXT(" %s"), Name);
		}
	}
	return FText::FromString(Label);
}

bool UCOMP_PrisonerTools::BeginCornHarvest(ACornStalkHarvestActor* Stalk)
{
	if (!Stalk || !GetWorld() || !GetOwner() || !GetOwner()->HasAuthority())
	{
		return false;
	}
	if (HarvestStalk && HarvestStalk != Stalk)
	{
		EndCornHarvest(false, TEXT("Baska kocana gectin, yarim kalan kocan ezildi!"));
	}
	HarvestStalk = Stalk;
	HarvestStep = 0;
	HarvestSequence.Reset();
	const int32 Len = FMath::Clamp(HarvestSequenceLength, 2, 8);
	bool bHasLeft = false, bHasRight = false;
	for (int32 i = 0; i < Len; ++i)
	{
		const uint8 B = FMath::RandBool() ? 1 : 0;
		HarvestSequence.Add(B);
		(B ? bHasRight : bHasLeft) = true;
	}
	// always both buttons in an order, so it has to be followed
	if (!bHasLeft || !bHasRight)
	{
		HarvestSequence[FMath::RandRange(0, Len - 1)] ^= 1;
	}
	HarvestStartTime = GetWorld()->GetTimeSeconds();
	LastHarvestClickTime = -1.0;
	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner()->GetController()))
	{
		PC->Client_ShowWorkProgress(GetHarvestLabel(), 0.f);
		PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(
			TEXT("Kocani bukup kopar: sirayla tikla (SOL / SAG fare), %d sn! Yanlis tik kocani ezer."), FMath::RoundToInt(HarvestTimeLimit))));
	}
	GetOwner()->ForceNetUpdate();
	return true;
}

void UCOMP_PrisonerTools::EndCornHarvest(bool bSuccess, const FString& FailReason)
{
	ACornStalkHarvestActor* Stalk = Cast<ACornStalkHarvestActor>(HarvestStalk);
	HarvestStalk = nullptr;
	HarvestSequence.Reset();
	HarvestStep = 0;
	if (GetOwner())
	{
		GetOwner()->ForceNetUpdate();
	}
	if (Stalk)
	{
		Stalk->FinishHarvest(Prisoner(), bSuccess, FailReason);
	}
}

void UCOMP_PrisonerTools::Server_HarvestClick_Implementation(bool bRightButton)
{
	// who: only this prisoner's own order; how far: the cob checks the distance; how often: spam guard + time limit
	ACornStalkHarvestActor* Stalk = Cast<ACornStalkHarvestActor>(HarvestStalk);
	if (!Stalk || !GetWorld() || Prisoner()->bIsTased || !HarvestSequence.IsValidIndex(HarvestStep))
	{
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	if (LastHarvestClickTime >= 0.0 && Now - LastHarvestClickTime < static_cast<double>(HarvestClickMinInterval))
	{
		return;
	}
	LastHarvestClickTime = Now;
	if (Now - HarvestStartTime > static_cast<double>(HarvestTimeLimit))
	{
		EndCornHarvest(false, TEXT("Gec kaldin, kocan kurudu!"));
		return;
	}
	if (FVector::Dist(Prisoner()->GetActorLocation(), Stalk->GetActorLocation()) > 420.f)
	{
		EndCornHarvest(false, TEXT("Kocandan uzaklastin, yarim kalan kocan dustu!"));
		return;
	}
	const uint8 Want = HarvestSequence[HarvestStep];
	if ((bRightButton ? 1 : 0) != Want)
	{
		EndCornHarvest(false, FString::Printf(TEXT("Yanlis tik (%s bekleniyordu), kocan ezildi!"), Want ? TEXT("SAG") : TEXT("SOL")));
		return;
	}
	++HarvestStep;
	if (HarvestStep >= HarvestSequence.Num())
	{
		EndCornHarvest(true, FString());
		return;
	}
	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner()->GetController()))
	{
		PC->Client_ShowWorkProgress(GetHarvestLabel(), static_cast<float>(HarvestStep) / HarvestSequence.Num());
	}
	GetOwner()->ForceNetUpdate();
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
	if (HarvestStalk != nullptr)
	{
		Server_HarvestClick(false); // F5-06: the left button is the next step of the corn order
		return;
	}
	if (HeldFloppingFish != nullptr)
	{
		Server_SlapHeldFish();
		return;
	}
	if (EquippedToolSlot == 4)
	{
		return; // G-01: left click does not touch the flashlight; T switches it (clicks to work kept switching it)
	}
	else if (EquippedToolSlot == 3)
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
				Server_ReelFishingLine();
			}
		}
		else
		{
			bChargingCast = true;
			CastChargeAlpha = 0.25f;
		}
	}
	else if (EquippedToolSlot > 0 && ToolSwingTimer <= 0.04f && ToolFlipTimer <= 0.02f)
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

void UCOMP_PrisonerTools::HandlePrimaryUseRelease()
{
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
	if (EquippedToolSlot != 3 || ActiveFishingBobber != nullptr || !GetWorld() || Prisoner()->bIsTased || !FMath::IsFinite(ChargeAlpha)
		|| HeldFloppingFish != nullptr || (Tactile && Tactile->GetActiveStation() != nullptr)
		|| (LastCastTime >= 0.0 && GetWorld()->GetTimeSeconds() - LastCastTime < 0.4))
	{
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

void UCOMP_PrisonerTools::Server_SlapHeldFish_Implementation()
{
	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	if (Prisoner()->bIsTased || (LastSlapTime >= 0.0 && Now - LastSlapTime < 0.2))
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
		Fish->AttachToComponent(Prisoner()->GetMesh(), FAttachmentTransformRules::SnapToTargetNotIncludingScale, RightHandBone);
		Fish->SetActorRelativeLocation(HandGrip.GetLocation());
		return;
	}
	Fish->AttachToComponent(Prisoner()->FirstPersonCamera, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
	Fish->SetActorRelativeLocation(FVector(46.f, 8.f, -14.f));
	Fish->SetActorRelativeRotation(FRotator(0.f, -85.f, 0.f));
}

void UCOMP_PrisonerTools::ClearHeldFloppingFish(ACaughtSeaActor* Fish)
{
	if (HeldFloppingFish == Fish)
	{
		HeldFloppingFish = nullptr;
		RefreshEquippedToolVisuals();
	}
}

void UCOMP_PrisonerTools::OnRep_HeldFloppingFish()
{
	if (HeldFloppingFish)
	{
		AttachCatchMeshToView(HeldFloppingFish);
	}
	RefreshEquippedToolVisuals();
}

FVector UCOMP_PrisonerTools::GetFishingRodTipWorldLocation() const
{
	if (Prisoner()->EquippedToolMesh && Prisoner()->EquippedToolMesh->IsVisible())
	{
		return Prisoner()->EquippedToolMesh->GetComponentTransform().TransformPosition(FVector(0.f, 0.f, 155.f));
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

void UCOMP_PrisonerTools::HandleFlipTool()
{
	if (EquippedToolSlot == 1 && ToolFlipTimer <= 0.02f)
	{
		Server_FlipPickAxeMode();
	}
}

void UCOMP_PrisonerTools::Server_FlipPickAxeMode_Implementation()
{
	if (EquippedToolSlot != 1)
	{
		return;
	}
	bPickAxeInAxeMode = !bPickAxeInAxeMode;
	OnRep_PickAxeMode();

	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner()->GetController()))
	{
		const FString ModeMsg = bPickAxeInAxeMode
			? TEXT("Alet cevrildi: BALTA (Agac Kesme)")
			: TEXT("Alet cevrildi: KAZMA (Maden Kazma)");
		PC->Client_ShowStatusMessage(FText::FromString(ModeMsg));
	}
}

void UCOMP_PrisonerTools::OnRep_PickAxeMode()
{
	if (EquippedToolSlot == 1)
	{
		FlipStartYaw = bPickAxeInAxeMode ? 166.f : -14.f;
		FlipTargetYaw = bPickAxeInAxeMode ? -14.f : 166.f;
		BaseToolRelRot = bPickAxeInAxeMode
			? FRotator(14.f, -14.f, -8.f)
			: FRotator(-14.f, 166.f, 8.f);
		BaseToolRelLoc = ViewToolLocation(0, BaseToolRelRot);
		ToolFlipTimer = 0.22f;
		if (bToolOnBody)
		{
			RefreshEquippedToolVisuals();
		}
	}
}

void UCOMP_PrisonerTools::Server_SwingTool_Implementation()
{
	if ((EquippedToolSlot != 1 && EquippedToolSlot != 2) || !Prisoner()->FirstPersonCamera || !GetWorld() || Prisoner()->bIsTased)
	{
		return;
	}

	const double Now = GetWorld()->GetTimeSeconds();
	if ((Now - LastServerSwingTime) < static_cast<double>(ServerSwingCooldown))
	{
		return;
	}
	if (Prisoner()->StaminaComponent && !Prisoner()->StaminaComponent->TryConsumeSwing())
	{
		return;
	}
	LastServerSwingTime = Now;

	Multicast_PlayToolSwing(IsDigSwing());
	PendingSwingHits.Add(Now + SwingContactTime);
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
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("Gardiyana vurdun! SINIRLENDI, KAC!!")), ENotifySeverity::Danger);
			}
			return;
		}
	}

	// G-15: a fleeing mole is small and quick: the server checks its own view ray against the mole's hit sphere first
	// (a corn cob's [E] sphere or a dropped bundle in front must not eat the blow). Pickaxe / axe or hoe, any state.
	if (AFarmMole* RayMole = AFarmMole::FindMoleOnSwingRay(GetWorld(), Start, Dir, 400.f, Prisoner()))
	{
		RayMole->ApplyHoeWhack(Prisoner());
		return;
	}

	if (GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params))
	{
		AActor* HitActor = Hit.GetActor();

		if (AAI_GuardPatrol* Guard = Cast<AAI_GuardPatrol>(HitActor))
		{
			Guard->ProvokeByPrisoner(Prisoner());
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner()->GetController()))
			{
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("Gardiyana vurdun! SINIRLENDI, KAC!!")), ENotifySeverity::Danger);
			}
			return;
		}

		if (EquippedToolSlot == 1)
		{
			if (AVoxelMineGrid* MineGrid = Cast<AVoxelMineGrid>(HitActor))
			{
				if (!bPickAxeInAxeMode)
				{
					MineGrid->HandlePickaxeHit(Prisoner(), Hit.GetComponent(), Hit.Item, Hit.ImpactPoint);
				}
				else if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner()->GetController()))
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Balta tarafi madeni kazmaz! [R] ile KAZMA tarafina cevir!")), ENotifySeverity::Warning);
				}
			}
			else if (ACaveCarvableWall* CarveWall = Cast<ACaveCarvableWall>(HitActor))
			{
				if (!bPickAxeInAxeMode)
				{
					CarveWall->HandlePickaxeCarve(Prisoner()->GetController(), Hit.ImpactPoint, Hit.ImpactNormal);
				}
				else if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner()->GetController()))
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Balta tarafi kayayi kazmaz! [R] ile KAZMA tarafina cevir!")), ENotifySeverity::Warning);
				}
			}
			else if (ACaveDiggableGrid* DigGrid = Cast<ACaveDiggableGrid>(HitActor))
			{
				if (!bPickAxeInAxeMode)
				{
					DigGrid->HandlePickaxeHit(Prisoner()->GetController(), Hit.ImpactPoint, Hit.ImpactNormal);
				}
				else if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner()->GetController()))
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Balta tarafi kayayi kazmaz! [R] ile KAZMA tarafina cevir!")), ENotifySeverity::Warning);
				}
			}
			else if (ACaveEmbeddedFindActor* EmbeddedFind = Cast<ACaveEmbeddedFindActor>(HitActor))
			{
				EmbeddedFind->Interact_Implementation(Prisoner()->GetController());
			}
			else if (AMineOreNode* OreNode = Cast<AMineOreNode>(HitActor))
			{
				if (!bPickAxeInAxeMode)
				{
					OreNode->ApplyPickaxeHit(Prisoner(), Hit.ImpactPoint);
				}
				else if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner()->GetController()))
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Balta tarafi cevheri kazmaz! [R] ile KAZMA tarafina cevir!")), ENotifySeverity::Warning);
				}
			}
			else if (AMineShaftRockLayer* RockLayer = Cast<AMineShaftRockLayer>(HitActor))
			{
				if (!bPickAxeInAxeMode)
				{
					RockLayer->ApplyPickaxeHit(Prisoner(), Hit.ImpactPoint);
				}
				else if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner()->GetController()))
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Balta tarafi kayayi kazmaz! [R] ile KAZMA tarafina cevir!")), ENotifySeverity::Warning);
				}
			}
			else if (AMineElevator* Elevator = Cast<AMineElevator>(HitActor))
			{
				if (Dir.Z < -0.25f)
				{
					if (!bPickAxeInAxeMode)
					{
						Elevator->DigRockUnderCage(Prisoner(), Hit.ImpactPoint);
					}
					else if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner()->GetController()))
					{
						PC->Client_ShowStatusMessage(FText::FromString(TEXT("Asansor tabanini kazmak icin [R] ile KAZMA tarafina cevir!")), ENotifySeverity::Warning);
					}
				}
			}
			else if (AChoppableTree* Tree = Cast<AChoppableTree>(HitActor))
			{
				if (bPickAxeInAxeMode)
				{
					Tree->ApplyAxeHit(Prisoner(), Hit.ImpactPoint, Dir);
				}
				else if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner()->GetController()))
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Kazma tarafi agaci kesmez! [R] ile BALTA tarafina cevir!")), ENotifySeverity::Warning);
				}
			}
			else if (AFarmMole* Mole = Cast<AFarmMole>(HitActor))
			{
				Mole->ApplyHoeWhack(Prisoner());
			}
			// G-15: the crop plots are scenery now (no hoe work, no warning)
		}
		else if (EquippedToolSlot == 2)
		{
			if (AFarmMole* Mole = Cast<AFarmMole>(HitActor))
			{
				Mole->ApplyHoeWhack(Prisoner());
			}
			else if (Cast<AChoppableTree>(HitActor))
			{
				if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner()->GetController()))
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Agac kesmek icin [1] BALTA kullan!")), ENotifySeverity::Warning);
				}
			}
		}
	}
}

void UCOMP_PrisonerTools::Server_EquipToolSlot_Implementation(int32 NewSlot)
{
	if (Prisoner()->bIsTased)
	{
		return;
	}
	EquippedToolSlot = FMath::Clamp(NewSlot, 0, 4);
	if (EquippedToolSlot != 3 && ActiveFishingBobber)
	{
		ActiveFishingBobber->Destroy();
		ActiveFishingBobber = nullptr;
	}
	// G-01: the beam burns only with the flashlight in the hand; another tool or empty hands put it out
	bFlashlightOn = (EquippedToolSlot == 4) && bFlashlightSwitchOn;
	RefreshEquippedToolVisuals();
}

void UCOMP_PrisonerTools::Server_ToggleFlashlight_Implementation()
{
	// G-01: the client only says "T pressed"; the server decides. One press per cooldown, none while tased.
	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	if (Prisoner()->bIsTased || (LastFlashlightToggleTime >= 0.0 && Now - LastFlashlightToggleTime < FlashlightToggleCooldown))
	{
		return;
	}
	LastFlashlightToggleTime = Now;
	if (EquippedToolSlot != 4)
	{
		// Another tool or empty hands: T takes the flashlight out and switches it on
		bFlashlightSwitchOn = true;
		Server_EquipToolSlot_Implementation(4);
		return;
	}
	bFlashlightSwitchOn = !bFlashlightSwitchOn;
	bFlashlightOn = bFlashlightSwitchOn;
	RefreshEquippedToolVisuals();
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

void UCOMP_PrisonerTools::UpdateFirstPersonArm()
{
	if (!Prisoner()->FirstPersonArmMesh || !Prisoner()->EquippedToolMesh)
	{
		return;
	}
	const int32 ToolIdx = EquippedToolSlot - 1;
	const bool bShowArm = !bToolOnBody && ToolIdx >= 0 && ToolIdx < 4 && Prisoner()->EquippedToolMesh->IsVisible();
	Prisoner()->FirstPersonArmMesh->SetVisibility(bShowArm);
	if (!bShowArm)
	{
		return;
	}

	Prisoner()->FirstPersonArmMesh->SetStaticMesh(EquippedToolSlot == 4 ? FirstPersonArm_Flashlight : FirstPersonArm_Shaft);

	// Follow the tool's swing, flip and reel motion: fist on the handle, forearm toward the elbow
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

void UCOMP_PrisonerTools::RefreshEquippedToolVisuals()
{
	bToolOnBody = ShouldShowToolOnBody();
	if (Prisoner()->EquippedToolMesh)
	{
		// Both hands are busy while holding a flopping fish (or a station's prop, G-15), so hide the tool completely
		const URYTactileComponent* Tactile = Prisoner()->GetTactileComponent();
		if (HeldFloppingFish != nullptr || (Tactile && Tactile->IsHoldingProp()))
		{
			Prisoner()->EquippedToolMesh->SetVisibility(false);
			if (Prisoner()->ToolReelMesh)
			{
				Prisoner()->ToolReelMesh->SetVisibility(false);
			}
			for (UStaticMeshComponent* Att : Prisoner()->EquippedUpgradeAttachments)
			{
				if (Att) { Att->SetVisibility(false); }
			}
		}
		else if (Prisoner()->FirstPersonCamera)
		{
			UStaticMesh* TargetMesh = nullptr;
			switch (EquippedToolSlot)
			{
			case 1:
				TargetMesh = ToolMesh_PickAxe;
				BaseToolRelRot = bPickAxeInAxeMode
					? FRotator(14.f, -14.f, -8.f)
					: FRotator(-14.f, 166.f, 8.f);
				break;
			case 2:
				TargetMesh = ToolMesh_Hoe;
				BaseToolRelRot = FRotator(16.f, -12.f, -6.f);
				break;
			case 3:
				TargetMesh = ToolMesh_FishingRod;
				BaseToolRelRot = FRotator(-20.f, 0.f, -4.f);
				break;
			case 4:
				TargetMesh = ToolMesh_Flashlight;
				BaseToolRelRot = FRotator(-82.f, -14.f, 0.f);
				break;
			default:
				TargetMesh = nullptr;
				break;
			}
			Prisoner()->EquippedToolMesh->SetStaticMesh(TargetMesh);
			Prisoner()->EquippedToolMesh->SetVisibility(TargetMesh != nullptr);

			const int32 ToolIdx = EquippedToolSlot - 1;
			if (TargetMesh)
			{
				const FHeldToolSetup& Setup = HeldToolSetups[ToolIdx];
				if (bToolOnBody)
				{
					Prisoner()->EquippedToolMesh->AttachToComponent(Prisoner()->GetMesh(), FAttachmentTransformRules::SnapToTargetNotIncludingScale, RightHandBone);
					// The spike side faces forward in pick mode, the blade in axe mode
					const FQuat Facing(FVector::UpVector, (ToolIdx == 0 && !bPickAxeInAxeMode) ? PI : 0.f);
					const FTransform ToolInGrip(Facing, Facing.RotateVector(-Setup.Grip * Setup.BodyScale), FVector(Setup.BodyScale));
					Prisoner()->EquippedToolMesh->SetRelativeTransform(ToolInGrip * HandGrip);
				}
				else
				{
					Prisoner()->EquippedToolMesh->AttachToComponent(Prisoner()->FirstPersonCamera, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
					BaseToolRelLoc = ViewToolLocation(ToolIdx, BaseToolRelRot);
					Prisoner()->EquippedToolMesh->SetRelativeTransform(FTransform(BaseToolRelRot, BaseToolRelLoc, FVector(Setup.ViewScale)));
				}
				Prisoner()->EquippedToolMesh->SetCastShadow(bToolOnBody);
			}

			// Show cumulative LV.2..LV.5 3D upgrade attachments directly on the held tool!
			const int32 ToolLv = (ToolIdx >= 0 && ToolIdx < 4) ? GetToolLevel(ToolIdx) : 1;
			for (int32 i = 0; i < Prisoner()->EquippedUpgradeAttachments.Num(); ++i)
			{
				if (UStaticMeshComponent* Att = Prisoner()->EquippedUpgradeAttachments[i])
				{
					const int32 TierLv = i + 2;
					const bool bShowAtt = (TargetMesh != nullptr && ToolIdx >= 0 && ToolIdx < 4 && ToolLv >= TierLv);
					if (bShowAtt)
					{
						UStaticMesh* AttMesh = AItemUpgradePreviewStage::LoadUpgradeAttachmentMesh(ToolIdx, TierLv);
						Att->SetStaticMesh(AttMesh);
						Att->SetVisibility(AttMesh != nullptr);
					}
					else
					{
						Att->SetVisibility(false);
					}
				}
			}

			if (Prisoner()->ToolReelMesh)
			{
				const bool bShowReel = (EquippedToolSlot == 3 && TargetMesh != nullptr && ToolMesh_FishingReel != nullptr);
				if (bShowReel)
				{
					Prisoner()->ToolReelMesh->SetStaticMesh(ToolMesh_FishingReel);
					Prisoner()->ToolReelMesh->SetRelativeLocation(FVector(-15.5f, 0.1f, 44.3f));
					Prisoner()->ToolReelMesh->SetRelativeScale3D(FVector::OneVector);
					Prisoner()->ToolReelMesh->SetRelativeRotation(FRotator(0.f, 0.f, ReelSpinAngle));
				}
				Prisoner()->ToolReelMesh->SetVisibility(bShowReel);
			}
		}
	}
	if (Prisoner()->FlashlightBeam)
	{
		Prisoner()->FlashlightBeam->SetVisibility(bFlashlightOn);
		// G-02: seen from outside (others' screens, third person) the beam leaves the flashlight's lens in the hand;
		// in your own first-person view it stays on the camera, so it lights where you look
		UStaticMeshComponent* Tool = Prisoner()->EquippedToolMesh;
		const bool bBeamOnTool = bToolOnBody && EquippedToolSlot == 4 && Tool && Tool->GetStaticMesh() && HeldFloppingFish == nullptr;
		USceneComponent* BeamParent = bBeamOnTool ? static_cast<USceneComponent*>(Tool) : static_cast<USceneComponent*>(Prisoner()->FirstPersonCamera);
		if (BeamParent && Prisoner()->FlashlightBeam->GetAttachParent() != BeamParent)
		{
			Prisoner()->FlashlightBeam->AttachToComponent(BeamParent, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
			Prisoner()->FlashlightBeam->SetAbsolute(false, false, true);
			Prisoner()->FlashlightBeam->SetWorldScale3D(FVector::OneVector);
			if (bBeamOnTool)
			{
				// The flashlight's lens is the top of the mesh (+Z, the shaft); a spot light shines along its +X
				Prisoner()->FlashlightBeam->SetRelativeLocationAndRotation(
					FVector(0.f, 0.f, Tool->GetStaticMesh()->GetBoundingBox().Max.Z), FRotator(90.f, 0.f, 0.f));
			}
			else
			{
				Prisoner()->FlashlightBeam->SetRelativeLocationAndRotation(FVector(54.f, 16.f, -13.f), FRotator::ZeroRotator);
			}
		}
		// F7-07: eight shadowed beams would cost more than all the island's lights; the beam you hold keeps its shadows
		const bool bOwnBeam = Prisoner()->IsLocallyControlled();
		if (Prisoner()->FlashlightBeam->CastShadows != bOwnBeam)
		{
			Prisoner()->FlashlightBeam->SetCastShadows(bOwnBeam);
		}
		// F7-11: the beam you hold stays at full strength; everyone else's is dimmer on your screen (looks only, guards
		// react to bFlashlightOn). Checked here because whether the pawn is ours is known only once it is possessed.
		const float Lumens = GetFlashlightLumens(bOwnBeam);
		if (!FMath::IsNearlyEqual(Prisoner()->FlashlightBeam->Intensity, Lumens))
		{
			Prisoner()->FlashlightBeam->SetIntensity(Lumens);
		}
	}
}

void UCOMP_PrisonerTools::TriggerToolSwing()
{
	// The first-person swing peaks when the body clip lands the blow, then settles back
	ToolSwingTimer = SwingContactTime + FirstPersonSwingRecovery;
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
		float SpinRateDegPerSec = 0.f;
		if (bChargingCast)
		{
			SpinRateDegPerSec = -160.f;
		}
		else if (ActiveFishingBobber)
		{
			switch (ActiveFishingBobber->BobberState)
			{
			case EFishingBobberState::Flying:
				SpinRateDegPerSec = -1140.f;
				break;
			case EFishingBobberState::Reeling:
				SpinRateDegPerSec = ActiveFishingBobber->bIsReelHeld
					? (280.f + ActiveFishingBobber->ReelSpeed * 980.f)
					: (ActiveFishingBobber->ReelSpeed * 420.f);
				break;
			default:
				break;
			}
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
		ToolFlipTimer = FMath::Max(0.f, ToolFlipTimer - DeltaSeconds);
		ToolSwingTimer = FMath::Max(0.f, ToolSwingTimer - DeltaSeconds);
		if (bChargingCast && EquippedToolSlot == 3)
		{
			CastChargeAlpha = FMath::Min(1.f, CastChargeAlpha + DeltaSeconds * 0.95f);
		}
		return;
	}

	// 1) Smooth 180-deg flip animation between Axe blade & Pick spike ([R])
	if (ToolFlipTimer > 0.f)
	{
		ToolFlipTimer = FMath::Max(0.f, ToolFlipTimer - DeltaSeconds);
		const float Alpha = 1.f - (ToolFlipTimer / 0.22f);
		const float Smooth = FMath::SmoothStep(0.f, 1.f, Alpha);
		const float Toss = FMath::Sin(Alpha * PI);

		FRotator FlipRot = BaseToolRelRot;
		FlipRot.Yaw = FMath::Lerp(FlipStartYaw, FlipTargetYaw, Smooth);
		FlipRot.Roll += Toss * 14.f;
		FVector FlipLoc = BaseToolRelLoc + FVector(0.f, 0.f, Toss * 6.5f);
		Prisoner()->EquippedToolMesh->SetRelativeLocation(FlipLoc);
		Prisoner()->EquippedToolMesh->SetRelativeRotation(FlipRot);
		return;
	}

	// 1.5) Fishing rod charge wind-up while holding Left Click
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

	// 2) Punchy Hurda-Pop swing curve: fast snap forward + bouncy settle
	if (ToolSwingTimer <= 0.f)
	{
		// Gentle rod pull wobble while reeling a hooked catch in first-person
		if (EquippedToolSlot == 3 && ActiveFishingBobber && ActiveFishingBobber->BobberState == EFishingBobberState::Reeling)
		{
			const float T = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.f;
			// G-15: the rod bends with the line's tension and is dragged to the side the fish pulls
			const float Tension = FMath::Max(ActiveFishingBobber->ReelSpeed * 0.6f, ActiveFishingBobber->LineTension);
			const float Pull = ActiveFishingBobber->FishPull;
			const float TugFreq = 12.f + Tension * 10.f;
			FRotator ReelRot = BaseToolRelRot;
			ReelRot.Pitch += -4.f + Tension * 10.f + FMath::Sin(T * TugFreq) * (1.2f + Tension * 2.8f);
			ReelRot.Roll += FMath::Cos(T * (TugFreq * 0.7f)) * (1.0f + Tension * 2.0f);
			ReelRot.Yaw += Pull * (6.f + 8.f * Tension);
			ReelRot.Roll += Pull * 9.f;
			Prisoner()->EquippedToolMesh->SetRelativeRotation(ReelRot);
			Prisoner()->EquippedToolMesh->SetRelativeLocation(BaseToolRelLoc + FVector(-Tension * 3.5f, 0.f, Tension * 2.0f));
		}
		return;
	}
	ToolSwingTimer = FMath::Max(0.f, ToolSwingTimer - DeltaSeconds);
	const float Elapsed = (SwingContactTime + FirstPersonSwingRecovery) - ToolSwingTimer;
	const float Swing = Elapsed < SwingContactTime
		? FMath::Sin(0.5f * PI * Elapsed / FMath::Max(0.01f, SwingContactTime))
		: FMath::Cos(0.5f * PI * FMath::Min(1.f, (Elapsed - SwingContactTime) / FirstPersonSwingRecovery));
	const float PitchDir = (EquippedToolSlot == 1 && !bPickAxeInAxeMode) ? 1.f : -1.f;
	FRotator SwingRot = BaseToolRelRot;
	SwingRot.Pitch += PitchDir * Swing * 58.f;
	SwingRot.Yaw   -= Swing * 18.f;
	FVector SwingLoc = BaseToolRelLoc + FVector(Swing * 14.f, -Swing * 6.f, -Swing * 8.f);
	Prisoner()->EquippedToolMesh->SetRelativeLocation(SwingLoc);
	Prisoner()->EquippedToolMesh->SetRelativeRotation(SwingRot);
}
