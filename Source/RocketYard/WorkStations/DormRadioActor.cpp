#include "WorkStations/DormRadioActor.h"
#include "Core/PC_PrisonerController.h"
#include "Components/AudioComponent.h"
#include "Components/BoxComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundWave.h"
#include "UObject/ConstructorHelpers.h"

ADormRadioActor::ADormRadioActor()
{
	bReplicates = true;
	PrimaryActorTick.bCanEverTick = true;

	RadioMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("RadioMesh"));
	RadioMesh->SetCollisionProfileName(TEXT("BlockAll"));
	RootComponent = RadioMesh;

	InteractBox = CreateDefaultSubobject<UBoxComponent>(TEXT("InteractBox"));
	InteractBox->SetupAttachment(RadioMesh);
	InteractBox->SetRelativeLocation(FVector(16.f, 0.f, 10.f));
	InteractBox->SetBoxExtent(FVector(34.f, 28.f, 22.f));
	InteractBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	InteractBox->SetCollisionResponseToAllChannels(ECR_Ignore);
	InteractBox->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> MeshFinder(TEXT("/Game/Art/DormIsland/SM_PrisonRadio.SM_PrisonRadio"));
	if (MeshFinder.Succeeded())
	{
		RadioMesh->SetStaticMesh(MeshFinder.Object);
	}

	static ConstructorHelpers::FObjectFinder<USoundWave> TrackFinder(TEXT("/Game/Audio/Environment/SFX_DormRadio_Track.SFX_DormRadio_Track"));
	if (TrackFinder.Succeeded())
	{
		RadioTrack = TrackFinder.Object;
	}

	MusicAudio = CreateDefaultSubobject<UAudioComponent>(TEXT("MusicAudio"));
	MusicAudio->SetupAttachment(RadioMesh);
	MusicAudio->SetRelativeLocation(FVector(6.f, 0.f, 8.f));
	MusicAudio->bAutoActivate = false;
	MusicAudio->bOverrideAttenuation = true;
	MusicAudio->AttenuationOverrides.bAttenuate = true;
	MusicAudio->AttenuationOverrides.bSpatialize = true;
	MusicAudio->AttenuationOverrides.AttenuationShapeExtents = FVector(280.f, 280.f, 280.f);
	MusicAudio->AttenuationOverrides.FalloffDistance = 1500.f;

	DialLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("DialLight"));
	DialLight->SetupAttachment(RadioMesh);
	DialLight->SetRelativeLocation(FVector(10.f, 6.f, 10.f));
	DialLight->SetIntensityUnits(ELightUnits::Lumens);
	DialLight->SetIntensity(0.f);
	DialLight->SetVisibility(false);
	DialLight->SetCastShadows(false);
}

void ADormRadioActor::BeginPlay()
{
	Super::BeginPlay();

	if (MusicAudio && RadioTrack)
	{
		RadioTrack->bLooping = true;
		MusicAudio->SetSound(RadioTrack);
	}
	RefreshPlaybackState();
}

void ADormRadioActor::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ADormRadioActor, bIsPlaying);
}

void ADormRadioActor::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (RadioMesh)
	{
		FRotator CurRot = RadioMesh->GetRelativeRotation();
		if (bIsPlaying)
		{
			const float T = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.f;
			const float Pulse = 1.0f + FMath::Abs(FMath::Sin(T * 10.5f)) * 0.045f;
			CurRot.Roll = FMath::Sin(T * 10.5f) * 4.5f;
			RadioMesh->SetRelativeScale3D(FVector(Pulse, Pulse, 1.0f + (Pulse - 1.0f) * 0.7f));
			RadioMesh->SetRelativeRotation(CurRot);
		}
		else
		{
			CurRot.Roll = 0.f;
			RadioMesh->SetRelativeScale3D(FVector::OneVector);
			RadioMesh->SetRelativeRotation(CurRot);
		}
	}
}

void ADormRadioActor::OnRep_IsPlaying()
{
	RefreshPlaybackState();
}

void ADormRadioActor::RefreshPlaybackState()
{
	if (MusicAudio)
	{
		if (bIsPlaying)
		{
			if (RadioTrack && MusicAudio->GetSound() != RadioTrack)
			{
				RadioTrack->bLooping = true;
				MusicAudio->SetSound(RadioTrack);
			}
			if (!MusicAudio->IsPlaying())
			{
				MusicAudio->Play(0.f);
			}
		}
		else
		{
			if (MusicAudio->IsPlaying())
			{
				MusicAudio->Stop();
			}
		}
	}

	if (DialLight)
	{
		DialLight->SetIntensity(0.f);
		DialLight->SetVisibility(false);
	}
}

void ADormRadioActor::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority())
	{
		return;
	}

	bIsPlaying = !bIsPlaying;
	RefreshPlaybackState();

	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor))
	{
		PC->Client_ShowStatusMessage(FText::FromString(
			bIsPlaying ? TEXT("Hucre 1 Radyosu acildi! Muzik caliyor...") : TEXT("Radyo kapatildi.")));
	}
}

FText ADormRadioActor::GetInteractPrompt_Implementation() const
{
	return FText::FromString(bIsPlaying ? TEXT("[E] Radyoyu Kapat") : TEXT("[E] Radyoyu Ac"));
}
