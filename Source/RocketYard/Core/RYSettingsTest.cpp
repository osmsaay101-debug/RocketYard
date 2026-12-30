// G-245, G-246: a changed key does the job and the old one does not; one slider moves only its own group of sounds.
//   -ExecCmds="Automation RunTests RocketYard.Settings;Quit"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "AudioDevice.h"
#include "AudioThread.h"
#include "Audio/RYVolumes.h"
#include "Core/RYKeys.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "GameFramework/InputSettings.h"
#include "GameFramework/PlayerController.h"
#include "Player/RYPlayerInput.h"
#include "Sound/SoundClass.h"
#include "Tests/AutomationCommon.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYSettingsKeysTest, "RocketYard.Settings.Keys", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYSettingsSoundTest, "RocketYard.Settings.Sound", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYSettingsKeysTest::RunTest(const FString& Parameters)
{
	const TArray<FKey> Before = RYKeys::Current();
	const auto ActionOf = [](const FKey& Key) { return RYKeys::Actions().IndexOfByPredicate([&Key](const RYKeys::FAction& A) { return A.Key == Key; }); };
	RYKeys::Save(RYKeys::Defaults());
	TestEqual(TEXT("nothing changed: the text stays"), RYKeys::InText(TEXT("[E] ile ye")), FString(TEXT("[E] ile ye")));

	TArray<FKey> Keys = RYKeys::Defaults();
	TestTrue(TEXT("a free key"), RYKeys::Give(Keys, ActionOf(EKeys::E), EKeys::K));
	TestTrue(TEXT("a key that is taken"), RYKeys::Give(Keys, ActionOf(EKeys::Q), EKeys::F));
	TestEqual(TEXT("the other one gets the old key"), Keys[ActionOf(EKeys::F)], EKeys::Q);
	TestFalse(TEXT("Esc is not for him"), RYKeys::Give(Keys, ActionOf(EKeys::E), EKeys::Escape));
	TestFalse(TEXT("nor the left button"), RYKeys::Give(Keys, ActionOf(EKeys::E), EKeys::LeftMouseButton));
	RYKeys::Save(Keys);

	TestEqual(TEXT("K means use"), RYKeys::Meant(EKeys::K), EKeys::E);
	TestFalse(TEXT("E means nothing now"), RYKeys::Meant(EKeys::E).IsValid());
	TestEqual(TEXT("swapped"), RYKeys::Meant(EKeys::F), EKeys::Q);
	TestEqual(TEXT("untouched"), RYKeys::Meant(EKeys::W), EKeys::W);
	TestEqual(TEXT("in a sentence"), RYKeys::InText(TEXT("[E] al, [F] bin, [SOL TIK] vur")), FString(TEXT("[K] al, [Q] bin, [SOL TIK] vur")));
	TestEqual(TEXT("on a key"), RYKeys::Shown(TEXT("W / E")), FString(TEXT("W / K")));

	// the machine that takes the presses
	TestTrue(TEXT("the game uses it"), UInputSettings::GetDefaultPlayerInputClass() == URYPlayerInput::StaticClass());
	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false);
	APlayerController* PC = World->SpawnActor<APlayerController>();
	URYPlayerInput* Input = NewObject<URYPlayerInput>(PC);
	const auto Press = [Input](const FKey& Key) { Input->InputKey(FInputKeyEventArgs(nullptr, INPUTDEVICEID_NONE, Key, IE_Pressed, FPlatformTime::Cycles64())); };
	Press(EKeys::E);
	TestNull(TEXT("the old key does nothing"), Input->GetKeyState(EKeys::E));
	Press(EKeys::K);
	TestNotNull(TEXT("the new key arrives as use"), Input->GetKeyState(EKeys::E));
	TestNull(TEXT("and not as itself"), Input->GetKeyState(EKeys::K));
	World->DestroyWorld(false);

	RYKeys::Save(RYKeys::Defaults());
	TestEqual(TEXT("back to the default"), RYKeys::Meant(EKeys::E), EKeys::E);
	RYKeys::Save(Before);
	return true;
}

bool FRYSettingsSoundTest::RunTest(const FString& Parameters)
{
	UWorld* World = GEngine->GetWorldContexts().Num() > 0 ? GEngine->GetWorldContexts()[0].World() : nullptr;
	if (!World || !World->GetAudioDevice())
	{
		AddError(TEXT("no sound in this run"));
		return false;
	}
	// written down, then heard the way every new world hears it
	const float Before = RYVolumes::Saved(ERYVolume::Ambience);
	RYVolumes::Save(ERYVolume::Ambience, 0.25f);
	RYVolumes::HearSaved(World);
	RYVolumes::Hear(World, ERYVolume::Voices, 1.5f);
	ADD_LATENT_AUTOMATION_COMMAND(FEngineWaitLatentCommand(1.5f));
	AddCommand(new FFunctionLatentCommand([this, World, Before]()
	{
		const TCHAR* const Names[] = { TEXT("Ambience"), TEXT("Effects"), TEXT("Steps"), TEXT("Music"), TEXT("Voices") };
		TArray<USoundClass*> Classes;
		for (const TCHAR* Name : Names)
		{
			Classes.Add(LoadObject<USoundClass>(nullptr, *FString::Printf(TEXT("/Game/Audio/Classes/SC_%s.SC_%s"), Name, Name)));
		}
		TArray<float> Heard;
		Heard.Init(-1.f, Classes.Num());
		FAudioDevice* Device = World->GetAudioDevice().GetAudioDevice();
		FAudioThread::RunCommandOnAudioThread([Device, &Classes, &Heard]()
		{
			for (int32 i = 0; i < Classes.Num(); ++i)
			{
				const FSoundClassProperties* Now = Device->GetSoundClassCurrentProperties(Classes[i]);
				Heard[i] = Now ? Now->Volume : -1.f;
			}
		});
		FAudioCommandFence Fence;
		Fence.BeginFence();
		Fence.Wait();
		const float Wanted[] = { 0.25f, RYVolumes::Saved(ERYVolume::Effects), RYVolumes::Saved(ERYVolume::Steps), RYVolumes::Saved(ERYVolume::Music), 1.5f };
		for (int32 i = 0; i < Heard.Num(); ++i)
		{
			TestNearlyEqual(Names[i], Heard[i], Wanted[i] * Classes[i]->Properties.Volume, 0.02f); // G-319: the class has its own level
		}
		RYVolumes::Save(ERYVolume::Ambience, Before);
		RYVolumes::HearSaved(World);
		return true;
	}));
	return true;
}

#endif
