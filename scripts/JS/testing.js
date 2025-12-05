export default {
  // Update nominee field
  updateNominee: async (index, field, value) => {
    let nominees = appsmith.store.nominees || [];
    nominees[index][field] = value;
    
    // Auto-calculate age if DOB is updated
    if (field === 'dob' && value) {
      const birthDate = moment(value, "DD-MM-YYYY");
      const age = moment().diff(birthDate, 'years');
      nominees[index]['age'] = age;
    }
    
    await storeValue('nominees', nominees, false);
  },
  
  // Add new nominee
  addNominee: async () => {
    let nominees = appsmith.store.nominees || [];
    const newId = nominees.length > 0 ? Math.max(...nominees.map(n => n.id)) + 1 : 1;
    
    nominees.push({
      id: newId,
      empName: "",
      relation: "",
      percentage: 0,
      dob: "",
      age: "",
      sex: "",
      mobile: "",
      email: ""
    });
    
    await storeValue('nominees', nominees, false);
  },
  
  // Remove nominee (only if more than 3)
  removeNominee: async (index) => {
    let nominees = appsmith.store.nominees || [];
    
    if (nominees.length > 3) {
      nominees.splice(index, 1);
      await storeValue('nominees', nominees, false);
    } else {
      showAlert("Minimum 3 nominees required", "error");
    }
  },
  
  // Validate total percentage
  validatePercentage: () => {
    const nominees = appsmith.store.nominees || [];
    const totalPercentage = nominees.reduce((sum, nominee) => sum + (parseFloat(nominee.percentage) || 0), 0);
    return totalPercentage === 100;
  },
  
  // Get total percentage
  getTotalPercentage: () => {
    const nominees = appsmith.store.nominees || [];
    return nominees.reduce((sum, nominee) => sum + (parseFloat(nominee.percentage) || 0), 0);
  },
	
	// Prepare data for database insertion
  prepareInsertData: () => {
    const nominees = appsmith.store.nominees || [];
    const empId = appsmith.store.employee_data.user.employee_id;
    
    // Transform data for database
    return nominees.map(nominee => ({
      emp_id: empId,
      dependant_name: nominee.empName || "",
      relation: nominee.relation || "",
      nominee_percentage: parseInt(nominee.percentage) || 0,
      date_of_birth: nominee.dob ? moment(nominee.dob).format('YYYY-MM-DD') : null,
      age: parseInt(nominee.age) || 0,
      gender: nominee.sex || "",
      mobile_no: nominee.mobile || "",
      email_id: nominee.email || "",
      active: true
    }));
  },
  
  // Validate before submission
  validateBeforeSubmit: () => {
    const nominees = appsmith.store.nominees || [];
    
    // Check minimum 3 nominees
    if (nominees.length < 3) {
      showAlert("Minimum 3 nominees required", "error");
      return false;
    }
    
    // Check total percentage = 100
    const totalPercentage = nominees.reduce((sum, n) => sum + (parseFloat(n.percentage) || 0), 0);
    if (totalPercentage !== 100) {
      showAlert("Total nominee percentage must equal 100%", "error");
      return false;
    }
    
    // Check all required fields
    for (let i = 0; i < nominees.length; i++) {
      const n = nominees[i];
      if (!n.empName || !n.relation || !n.percentage || !n.dob || !n.sex || !n.mobile || !n.email) {
        showAlert(`Please fill all required fields for Nominee ${i + 1}`, "error");
        return false;
      }
      
      // Validate email format
      const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
      if (!emailRegex.test(n.email)) {
        showAlert(`Invalid email format for Nominee ${i + 1}`, "error");
        return false;
      }
      
      // Validate mobile format (10 digits)
      const mobileRegex = /^[0-9]{10}$/;
      if (!mobileRegex.test(n.mobile)) {
        showAlert(`Mobile number must be 10 digits for Nominee ${i + 1}`, "error");
        return false;
      }
    }
    
    return true;
  },
  
  // Submit data with transaction
  submitNominees: async () => {
    // Validate first
    if (!this.validateBeforeSubmit()) {
      return;
    }
    
    try {
      showAlert("Saving nominees...", "info");
			const preparedData = this.prepareInsertData();
    	console.log("Data to insert:", preparedData);
      
      // Step 1: Deactivate old records
      await DeactivateOldNominees.run();
      
      // Step 2: Insert new records
      await InsertNominees.run({ nomineesData: JSON.stringify(preparedData) });
      
      showAlert("Nominees saved successfully!", "success");
      
      // Optional: Clear form or navigate
      //resetWidget("Form1");
      navigateTo('Main Page');
      
    } catch (error) {
      showAlert("Error saving nominees: " + error.message, "error");
      console.error("Submission error:", error);
    }
  },
  
  // ... keep all your other existing functions
  calculateAgeAccurate: (dobString) => {
    if (!dobString) return "";
    
    const today = new Date();
    const birthDate = new Date(dobString);
    
    let age = today.getFullYear() - birthDate.getFullYear();
    const monthDiff = today.getMonth() - birthDate.getMonth();
    
    if (monthDiff < 0 || (monthDiff === 0 && today.getDate() < birthDate.getDate())) {
      age--;
    }
    
    return age;
  },
  
  updateDOBAndAge: async (index, dob) => {
    let nominees = appsmith.store.nominees || [];
    nominees[index].dob = dob;
    nominees[index].age = this.calculateAgeAccurate(dob);
    await storeValue('nominees', nominees, false);
  },
	
}
