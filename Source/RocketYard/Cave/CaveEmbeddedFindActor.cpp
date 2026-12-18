#include "Cave/CaveEmbeddedFindActor.h"
#include "Cave/CaveMinecart.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "TimerManager.h"

ACaveEmbeddedFindActor::ACaveEmbeddedFindActor()
{
	bReplicates = true;

	FindGlowLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("FindGlowLight"));
	FindGlowLight->SetupAttachment(RootComponent);
	FindGlowLight->SetIntensity(2.2f);
	FindGlowLight->SetAttenuationRadius(320.f);
	FindGlowLight->SetCastShadows(false);
	FindGlowLight->SetUseInverseSquaredFalloff(false);
}

void ACaveEmbeddedFindActor::BeginPlay()
{
	Super::BeginPlay();
	ApplyEmbeddedVisuals();
	if (HasAuthority())
	{
		// the wall writes FindKind after the spawn, when this has already run with the default kind
		GetWorldTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this, [this]() { if (!bIsBeingMined) { ApplyEmbeddedVisuals(); } }));
	}
}

void ACaveEmbeddedFindActor::SettleDiamondKind()
{
	if (HasAuthority() && FindKind == ECaveEmbeddedFindKind::DiamondCluster && VeinMode != ECaveVeinMode::PrecisionDiamond && !bIsBeingMined)
	{
		ApplyEmbeddedVisuals();
	}
}

void ACaveEmbeddedFindActor::Interact_Implementation(AController* Interactor)
{
	SettleDiamondKind(); // a diamond always opens the diamond's own game
	Super::Interact_Implementation(Interactor);
}

FText ACaveEmbeddedFindActor::DiamondFindName() const
{
	return FText::FromString(TEXT("Saf Kacak Elmas")); // what HandleExtractionComplete offers
}

void ACaveEmbeddedFindActor::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ACaveEmbeddedFindActor, FindKind);
	DOREPLIFETIME(ACaveEmbeddedFindActor, EmbeddedPropType);
}

void ACaveEmbeddedFindActor::OnRep_FindSetup()
{
	ApplyEmbeddedVisuals();
}

void ACaveEmbeddedFindActor::ApplyEmbeddedVisuals()
{
	const TCHAR* MeshPath = nullptr;
	FLinearColor GlowColor(1.f, 0.80f, 0.25f, 1.f);

	switch (FindKind)
	{
	case ECaveEmbeddedFindKind::IronOre:
		VeinMode = ECaveVeinMode::WeakSpotCrack;
		MeshPath = TEXT("/Game/Art/CaveProps/SM_Ore_IronChunk.SM_Ore_IronChunk");
		GlowColor = FLinearColor(0.75f, 0.80f, 0.90f, 1.f);
		break;

	case ECaveEmbeddedFindKind::GoldNugget:
		VeinMode = ECaveVeinMode::WeakSpotCrack;
		MeshPath = TEXT("/Game/Art/CaveProps/SM_Ore_GoldNugget.SM_Ore_GoldNugget");
		GlowColor = FLinearColor(1.f, 0.82f, 0.20f, 1.f);
		break;

	case ECaveEmbeddedFindKind::DiamondCluster:
		VeinMode = ECaveVeinMode::PrecisionDiamond;
		MeshPath = TEXT("/Game/Art/CaveProps/SM_Ore_DiamondCluster.SM_Ore_DiamondCluster");
		GlowColor = FLinearColor(0.25f, 0.90f, 1.f, 1.f);
		break;

	case ECaveEmbeddedFindKind::AbsurdProp:
		VeinMode = ECaveVeinMode::WeakSpotCrack;
		GlowColor = FLinearColor(0.95f, 0.50f, 0.95f, 1.f);
		switch (EmbeddedPropType)
		{
		case ECaveAbsurdPropType::RustyAirhorn:   MeshPath = TEXT("/Game/Art/CaveProps/SM_Prop_RustyAirhorn.SM_Prop_RustyAirhorn"); break;
		case ECaveAbsurdPropType::SF6Canister:    MeshPath = TEXT("/Game/Art/CaveProps/SM_Prop_HeliumCanister.SM_Prop_HeliumCanister"); break;
		case ECaveAbsurdPropType::SlipperyOilCan: MeshPath = TEXT("/Game/Art/CaveProps/SM_Prop_SlipperyOilCan.SM_Prop_SlipperyOilCan"); break;
		case ECaveAbsurdPropType::FoolsDiamond:   MeshPath = TEXT("/Game/Art/CaveProps/SM_Prop_FoolsDiamond.SM_Prop_FoolsDiamond"); break;
		case ECaveAbsurdPropType::OldPrisonRadio: MeshPath = TEXT("/Game/Art/CaveProps/SM_Prop_OldPrisonRadio.SM_Prop_OldPrisonRadio"); break;
		case ECaveAbsurdPropType::GoldenTooth:    MeshPath = TEXT("/Game/Art/CaveProps/SM_Prop_GoldenTooth.SM_Prop_GoldenTooth"); break;
		default: break;
		}
		break;
	}

	if (MeshPath && StationMesh)
	{
		if (UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, MeshPath))
		{
			StationMesh->SetStaticMesh(Mesh);
			StationMesh->SetRelativeScale3D(FVector(1.25f));
		}
	}

	if (FindGlowLight)
	{
		FindGlowLight->SetLightColor(GlowColor);
	}
}

bool ACaveEmbeddedFindActor::HandleExtractionComplete(AController* Interactor, bool bSuccess, bool bPerfectExtract, int32 MissCount)
{
	if (!HasAuthority() || !Interactor)
	{
		return true;
	}

	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Interactor->GetPawn());
	UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;

	if (!bSuccess)
	{
		// Keep embedded in wall so player can try again!
		FinishMiningSession(Interactor, false);
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Cikarma basarisiz! Esya hala toprakta gomulu, tekrar dene.")), ENotifySeverity::Warning);
		}
		return true;
	}

	FinishMiningSession(Interactor, false);

	switch (FindKind)
	{
	case ECaveEmbeddedFindKind::IronOre:
		if (Stash)
		{
			FInventoryItemData Iron;
			Iron.ItemId = FName(TEXT("Iron"));
			Iron.DisplayName = FText::FromString(TEXT("Demir Cevheri"));
			Iron.Category = EItemCategory::LegalQuota;
			Iron.QuotaValue = 3;
			Iron.Quantity = 1;
			Stash->AddLegalItem(Iron);
		}
		if (LinkedMinecart)
		{
			LinkedMinecart->AddOre((MissCount == 0) ? 3 : 2);
		}
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Demir cevheri topraktan cikarildi! (+3 Kota & Arabaya Cevher)")), ENotifySeverity::Success);
		}
		break;

	case ECaveEmbeddedFindKind::GoldNugget:
		if (PC)
		{
			FInventoryItemData Gold;
			Gold.ItemId = FName(TEXT("GoldNugget"));
			Gold.DisplayName = FText::FromString(TEXT("Ham Altin Kulcesi"));
			Gold.Category = EItemCategory::Contraband;
			Gold.BaseValue = 250;
			Gold.QuotaValue = 3;
			Gold.Quantity = 1;
			PC->OfferContrabandFind(Gold, this);
		}
		break;

	case ECaveEmbeddedFindKind::DiamondCluster:
		if (bPerfectExtract)
		{
			if (PC)
			{
				FInventoryItemData Diamond;
				Diamond.ItemId = FName(TEXT("Diamond"));
				Diamond.DisplayName = FText::FromString(TEXT("Saf Kacak Elmas"));
				Diamond.Category = EItemCategory::Contraband;
				Diamond.BaseValue = 550;
				Diamond.QuotaValue = 5;
				Diamond.Quantity = 1;
				PC->OfferContrabandFind(Diamond, this);
			}
		}
		else
		{
			if (Stash)
			{
				Stash->AddLegalItem(NormalDrop);
			}
			if (PC)
			{
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("Elmas kirildi! Sadece tas parcasi kaldi.")), ENotifySeverity::Warning);
			}
		}
		break;

	case ECaveEmbeddedFindKind::AbsurdProp:
		if (UWorld* World = GetWorld())
		{
			FActorSpawnParameters Params;
			Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
			const FVector SpawnPos = GetActorLocation() + GetActorForwardVector() * 45.f;
			if (ACaveAbsurdPropActor* FreedProp = World->SpawnActor<ACaveAbsurdPropActor>(ACaveAbsurdPropActor::StaticClass(), SpawnPos, FRotator::ZeroRotator, Params))
			{
				FreedProp->PropType = EmbeddedPropType;
				FreedProp->LinkedNoiseManager = LinkedNoiseManager;
			}
		}
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Gomulu cisim topraktan cikarildi! Artik [E] ile kullanabilirsin!")), ENotifySeverity::Success);
		}
		break;
	}

	// Freed from the wall -> remove embedded actor!
	Destroy();
	return true;
}

FText ACaveEmbeddedFindActor::GetInteractPrompt_Implementation() const
{
	if (bIsBeingMined)
	{
		return FText::FromString(TEXT("Baska bir mahkum cikariliyor..."));
	}

	switch (FindKind)
	{
	case ECaveEmbeddedFindKind::IronOre:        return FText::FromString(TEXT("[E] Gomulu Demir Cevherini Cikar (Mini Oyun)"));
	case ECaveEmbeddedFindKind::GoldNugget:     return FText::FromString(TEXT("[E] Gomulu Altin Kulcesini Cikar (Mini Oyun)"));
	case ECaveEmbeddedFindKind::DiamondCluster: return FText::FromString(TEXT("[E] Gomulu Elmasi Hassas Sok (Mini Oyun)"));
	case ECaveEmbeddedFindKind::AbsurdProp:     return FText::FromString(TEXT("[E] Topraga Gomulu Garip Cismi Cikar (Mini Oyun)"));
	default:                                    return FText::FromString(TEXT("[E] Topraktan Cikar"));
	}
}
