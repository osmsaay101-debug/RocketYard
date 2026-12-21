#include "Cave/CaveAbsurdPropActor.h"
#include "Cave/CaveNoiseManager.h"
#include "Components/AudioComponent.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Sound/SoundBase.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"

ACaveAbsurdPropActor::ACaveAbsurdPropActor()
{
	bReplicates = true;

	PropMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PropMesh"));
	RootComponent = PropMesh;
	PropMesh->SetCollisionProfileName(TEXT("BlockAllDynamic"));

	EffectTrigger = CreateDefaultSubobject<USphereComponent>(TEXT("EffectTrigger"));
	EffectTrigger->SetupAttachment(RootComponent);
	EffectTrigger->InitSphereRadius(110.f);
	EffectTrigger->SetCollisionProfileName(TEXT("OverlapAllDynamic"));
	EffectTrigger->OnComponentBeginOverlap.AddDynamic(this, &ACaveAbsurdPropActor::HandleOilOverlap);

	PropAudio = CreateDefaultSubobject<UAudioComponent>(TEXT("PropAudio"));
	PropAudio->SetupAttachment(RootComponent);
	PropAudio->bAutoActivate = false;
	PropAudio->bAllowSpatialization = true;
	PropAudio->bOverrideAttenuation = true;
	PropAudio->AttenuationOverrides.FalloffDistance = 1800.f;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeMesh(TEXT("/Engine/BasicShapes/Cube.Cube"));
	if (CubeMesh.Succeeded())
	{
		PropMesh->SetStaticMesh(CubeMesh.Object);
		PropMesh->SetRelativeScale3D(FVector(0.35f, 0.35f, 0.35f));
	}
}

void ACaveAbsurdPropActor::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	ResolveDefaultAssets();
}

void ACaveAbsurdPropActor::BeginPlay()
{
	Super::BeginPlay();
	if (HasAuthority() && PropType == ECaveAbsurdPropType::SnareDrum && UsesRemaining < 12)
	{
		UsesRemaining = 12;
	}
	ResolveDefaultAssets();
	ApplyPropVisualsAndAudio();
}

void ACaveAbsurdPropActor::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ACaveAbsurdPropActor, PropType);
	DOREPLIFETIME(ACaveAbsurdPropActor, bIsActivated);
	DOREPLIFETIME(ACaveAbsurdPropActor, UsesRemaining);
}

void ACaveAbsurdPropActor::ResolveDefaultAssets()
{
	if (!RadioMusicSound)
	{
		RadioMusicSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Audio/Radio/SFX_Radio_IslandHarborLoop.SFX_Radio_IslandHarborLoop"));
	}
	if (!AirhornSound)
	{
		AirhornSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Audio/Radio/SFX_Prop_RustyAirhorn.SFX_Prop_RustyAirhorn"));
	}
	if (!SnareDrumSound)
	{
		SnareDrumSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Audio/Radio/SFX_Prop_SnareDrum.SFX_Prop_SnareDrum"));
		if (!SnareDrumSound)
		{
			SnareDrumSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Audio/Environment/SFX_Mine_ElevatorBell.SFX_Mine_ElevatorBell"));
		}
	}

	// Auto-load K3's custom meshes when present under /Game/Art/CaveProps/
	const TCHAR* CustomMeshPath = nullptr;
	switch (PropType)
	{
	case ECaveAbsurdPropType::RustyAirhorn:    CustomMeshPath = TEXT("/Game/Art/CaveProps/SM_Prop_RustyAirhorn.SM_Prop_RustyAirhorn"); break;
	case ECaveAbsurdPropType::SF6Canister:     CustomMeshPath = TEXT("/Game/Art/CaveProps/SM_Prop_SF6Canister.SM_Prop_SF6Canister"); break;
	case ECaveAbsurdPropType::SlipperyOilCan:  CustomMeshPath = TEXT("/Game/Art/CaveProps/SM_Prop_SlipperyOilCan.SM_Prop_SlipperyOilCan"); break;
	case ECaveAbsurdPropType::FoolsDiamond:    CustomMeshPath = TEXT("/Game/Art/CaveProps/SM_Prop_FoolsDiamond.SM_Prop_FoolsDiamond"); break;
	case ECaveAbsurdPropType::OldPrisonRadio:  CustomMeshPath = TEXT("/Game/Art/CaveProps/SM_Prop_OldPrisonRadio.SM_Prop_OldPrisonRadio"); break;
	case ECaveAbsurdPropType::GoldenTooth:     CustomMeshPath = TEXT("/Game/Art/CaveProps/SM_Prop_GoldenTooth.SM_Prop_GoldenTooth"); break;
	case ECaveAbsurdPropType::SnareDrum:       CustomMeshPath = TEXT("/Game/Art/CaveProps/SM_Prop_SnareDrum.SM_Prop_SnareDrum"); break;
	default: break;
	}
	if (CustomMeshPath)
	{
		UStaticMesh* LoadedMesh = LoadObject<UStaticMesh>(nullptr, CustomMeshPath);
		if (!LoadedMesh && PropType == ECaveAbsurdPropType::SF6Canister)
		{
			LoadedMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Art/CaveProps/SM_Prop_HeliumCanister.SM_Prop_HeliumCanister"));
		}
		if (LoadedMesh)
		{
			PropMesh->SetStaticMesh(LoadedMesh);
			PropMesh->SetRelativeScale3D(FVector::OneVector);
		}
	}
}

void ACaveAbsurdPropActor::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority() || !Interactor)
	{
		return;
	}

	UWorld* World = GetWorld();
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);

	switch (PropType)
	{
	case ECaveAbsurdPropType::RustyAirhorn:
	{
		Multicast_PlayAirhornBlast();
		if (!LinkedNoiseManager && World)
		{
			for (TActorIterator<ACaveNoiseManager> It(World); It; ++It)
			{
				LinkedNoiseManager = *It;
				break;
			}
		}
		if (LinkedNoiseManager)
		{
			LinkedNoiseManager->AddNoise(30.f, Interactor);
		}
		if (World)
		{
			for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
			{
				if (APC_PrisonerController* OtherPC = Cast<APC_PrisonerController>(It->Get()))
				{
					OtherPC->Client_ShowStatusMessage(FText::FromString(TEXT("BAAAAM!! Biri pasli havali korna caldi! (+30 Magara Gurultusu)")), ENotifySeverity::Warning);
				}
			}
		}
		UsesRemaining--;
		if (UsesRemaining <= 0)
		{
			Destroy();
		}
		break;
	}

	case ECaveAbsurdPropType::SF6Canister:
	{
		// Sulfur Hexafluoride (SF6): deepens voice (-6 semitones) for 4 minutes (240s) for everyone nearby!
		int32 Affected = 0;
		if (World)
		{
			for (TActorIterator<ACH_Prisoner> It(World); It; ++It)
			{
				ACH_Prisoner* P = *It;
				if (!P || FVector::DistSquared(P->GetActorLocation(), GetActorLocation()) > FMath::Square(480.f))
				{
					continue;
				}
				if (UCOMP_PrisonerStash* Stash = P->GetStashComponent())
				{
					Stash->ApplyVoicePitchEffect(-6.0f, 240.f);
					Affected++;
				}
				if (APC_PrisonerController* OtherPC = Cast<APC_PrisonerController>(P->GetController()))
				{
					OtherPC->Client_ShowStatusMessage(FText::FromString(TEXT("SF6 Agir Gaz soludun! Sesin 4 dk boyunca DEV gibi kalinlasti!")));
				}
			}
		}
		UsesRemaining--;
		if (UsesRemaining <= 0)
		{
			Destroy();
		}
		break;
	}

	case ECaveAbsurdPropType::SlipperyOilCan:
	{
		bIsActivated = true;
		ApplyPropVisualsAndAudio();
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Kaygan yag yere dokuldu! Ustunden gecen kayip savrulacak!")));
		}
		break;
	}

	case ECaveAbsurdPropType::FoolsDiamond:
	{
		if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Interactor->GetPawn()))
		{
			if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
			{
				FInventoryItemData Fake;
				Fake.ItemId = FName(TEXT("FoolsDiamond"));
				Fake.DisplayName = FText::FromString(TEXT("Sahte Elmas"));
				Fake.Category = EItemCategory::Contraband;
				Fake.BaseValue = 1;
				Fake.QuotaValue = 0;
				Fake.Quantity = 1;
				Stash->AddContrabandItem(Fake);
			}
		}
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Sahte Elmas cebine eklendi! (Dedektorde oter ama $1 degerinde!)")));
		}
		Destroy();
		break;
	}

	case ECaveAbsurdPropType::OldPrisonRadio:
	{
		bIsActivated = !bIsActivated;
		ApplyPropVisualsAndAudio();
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(bIsActivated
				? TEXT("Pasli Radyo acildi! (Ada Liman Muzigi caliyor)")
				: TEXT("Pasli Radyo kapatildi.")));
		}
		break;
	}

	case ECaveAbsurdPropType::GoldenTooth:
	{
		if (PC)
		{
			FInventoryItemData Tooth;
			Tooth.ItemId = FName(TEXT("GoldenTooth"));
			Tooth.DisplayName = FText::FromString(TEXT("Eski Mahkumun Altin Disi"));
			Tooth.Category = EItemCategory::Contraband;
			Tooth.BaseValue = 350;
			Tooth.QuotaValue = 3;
			Tooth.Quantity = 1;
			PC->OfferContrabandFind(Tooth, this);
		}
		Destroy();
		break;
	}

	case ECaveAbsurdPropType::SnareDrum:
	{
		Multicast_PlaySnareDrum();
		if (World)
		{
			for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
			{
				if (APC_PrisonerController* OtherPC = Cast<APC_PrisonerController>(It->Get()))
				{
					OtherPC->Client_ShowStatusMessage(FText::FromString(TEXT("TRRR-DUM-TISS!! Biri magarada trampet caldi!")), ENotifySeverity::Info);
				}
			}
		}
		UsesRemaining--;
		if (UsesRemaining <= 0)
		{
			Destroy();
		}
		break;
	}
	}
}

void ACaveAbsurdPropActor::HandleOilOverlap(
	UPrimitiveComponent* OverlappedComp,
	AActor* OtherActor,
	UPrimitiveComponent* OtherComp,
	int32 OtherBodyIndex,
	bool bFromSweep,
	const FHitResult& SweepResult)
{
	if (!HasAuthority() || PropType != ECaveAbsurdPropType::SlipperyOilCan || !bIsActivated)
	{
		return;
	}

	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	if (Now - LastOilSlipTime < 1.5)
	{
		return;
	}

	if (ACharacter* Victim = Cast<ACharacter>(OtherActor))
	{
		LastOilSlipTime = Now;
		const FVector Fwd = Victim->GetActorForwardVector();
		Victim->LaunchCharacter(Fwd * 650.f + FVector(0.f, 0.f, 260.f), true, true);
		if (APC_PrisonerController* VictimPC = Cast<APC_PrisonerController>(Victim->GetController()))
		{
			VictimPC->Client_ShowStatusMessage(FText::FromString(TEXT("Yaga bastin! Kayip savruldun!")), ENotifySeverity::Warning);
		}
	}
}

void ACaveAbsurdPropActor::Multicast_PlayAirhornBlast_Implementation()
{
	if (AirhornSound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, AirhornSound, GetActorLocation(), 1.0f, 1.0f);
	}
}

void ACaveAbsurdPropActor::Multicast_PlaySnareDrum_Implementation()
{
	if (SnareDrumSound && PropAudio)
	{
		PropAudio->AttenuationOverrides.FalloffDistance = 2400.f;
		PropAudio->SetSound(SnareDrumSound);
		PropAudio->SetPitchMultiplier(FMath::FRandRange(0.95f, 1.07f));
		PropAudio->Play();
	}
	else if (SnareDrumSound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, SnareDrumSound, GetActorLocation(), 1.0f, FMath::FRandRange(0.95f, 1.07f));
	}
	if (PropMesh)
	{
		PropMesh->SetRelativeScale3D(FVector(1.16f, 1.16f, 0.86f));
		if (UWorld* World = GetWorld())
		{
			TWeakObjectPtr<UStaticMeshComponent> WeakMesh(PropMesh);
			FTimerHandle BounceTimer;
			World->GetTimerManager().SetTimer(BounceTimer, [WeakMesh]()
			{
				if (WeakMesh.IsValid())
				{
					WeakMesh->SetRelativeScale3D(FVector::OneVector);
				}
			}, 0.14f, false);
		}
	}
}

void ACaveAbsurdPropActor::OnRep_PropState()
{
	ApplyPropVisualsAndAudio();
}

void ACaveAbsurdPropActor::ApplyPropVisualsAndAudio()
{
	if (PropType == ECaveAbsurdPropType::OldPrisonRadio && PropAudio)
	{
		if (bIsActivated)
		{
			if (RadioMusicSound && PropAudio->Sound != RadioMusicSound)
			{
				PropAudio->SetSound(RadioMusicSound);
			}
			if (PropAudio->Sound && !PropAudio->IsPlaying())
			{
				PropAudio->Play();
			}
		}
		else if (PropAudio->IsPlaying())
		{
			PropAudio->Stop();
		}
	}
	else if (PropType == ECaveAbsurdPropType::SlipperyOilCan && bIsActivated && PropMesh)
	{
		PropMesh->SetRelativeScale3D(FVector(0.95f, 0.95f, 0.06f));
		PropMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
}

FText ACaveAbsurdPropActor::GetInteractPrompt_Implementation() const
{
	switch (PropType)
	{
	case ECaveAbsurdPropType::RustyAirhorn:
		return FText::FromString(FString::Printf(TEXT("[E] Pasli Havali Kornayi Cal! (%d Hak)"), UsesRemaining));
	case ECaveAbsurdPropType::SF6Canister:
		return FText::FromString(FString::Printf(TEXT("[E] SF6 Agir Gaz Sik (4dk Kalin Ses | %d Hak)"), UsesRemaining));
	case ECaveAbsurdPropType::SlipperyOilCan:
		return bIsActivated ? FText::GetEmpty() : FText::FromString(TEXT("[E] Kaygan Yag Tuzagi Dok"));
	case ECaveAbsurdPropType::FoolsDiamond:
		return FText::FromString(TEXT("[E] Parlak Elmasi Al (?)"));
	case ECaveAbsurdPropType::OldPrisonRadio:
		return bIsActivated ? FText::FromString(TEXT("[E] Pasli Radyoyu Kapat")) : FText::FromString(TEXT("[E] Pasli Radyoyu Ac (Ada Liman Muzigi)"));
	case ECaveAbsurdPropType::GoldenTooth:
		return FText::FromString(TEXT("[E] Altin Disi Al (Antika)"));
	case ECaveAbsurdPropType::SnareDrum:
		return FText::FromString(FString::Printf(TEXT("[E] Trampet Cal! (Ba-Dum-Tiss! | %d Hak)"), UsesRemaining));
	default:
		return FText::FromString(TEXT("[E] Incele"));
	}
}
